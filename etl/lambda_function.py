"""AWS Lambda ETL handler: S3 ObjectCreated -> validate/transform/alert -> PostgreSQL.

Error policy
  * PERMANENT errors (malformed event, invalid JSON, object missing): logged, counted, NOT raised
    (retrying cannot fix them).
  * TRANSIENT errors (S3 unavailable, DB unavailable): raised so Lambda's async retry applies.

STATUS: implemented and unit-tested locally. NOT deployed to AWS.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any
from urllib.parse import unquote_plus

import db
from config import load_thresholds
from transformer import ACCEPTED, REJECTED, process_batch

logger = logging.getLogger()
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

PERMANENT_S3_CODES = {"NoSuchKey", "404", "NotFound"}


class InvalidEventError(Exception):
    """The Lambda event is not a valid S3 notification."""


class InvalidPayloadError(Exception):
    """The S3 object body is not valid telemetry JSON."""


class S3ReadError(Exception):
    """Transient failure reading from S3."""


def parse_s3_event(event: Any) -> list[tuple[str, str]]:
    """Extract (bucket, key) pairs from an S3 ObjectCreated event."""
    if not isinstance(event, dict) or not isinstance(event.get("Records"), list) or not event["Records"]:
        raise InvalidEventError("event has no 'Records' list")
    pairs: list[tuple[str, str]] = []
    for i, rec in enumerate(event["Records"]):
        try:
            event_name = rec["eventName"]
            if not str(event_name).startswith("ObjectCreated"):
                logger.info("Ignoring non-ObjectCreated event: %s", event_name)
                continue
            bucket = rec["s3"]["bucket"]["name"]
            key = unquote_plus(rec["s3"]["object"]["key"])  # S3 URL-encodes keys in events
        except (KeyError, TypeError, AttributeError) as exc:
            raise InvalidEventError(f"record {i} is not a valid S3 record: {exc!r}") from exc
        pairs.append((bucket, key))
    return pairs


def parse_telemetry_body(body: bytes) -> list[Any]:
    """Parse the object body: a JSON array of records, or a single record object."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidPayloadError(f"invalid JSON: {exc}") from exc
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return data
    raise InvalidPayloadError(f"JSON root must be an array or object, got {type(data).__name__}")


def get_s3_client() -> Any:
    import boto3

    return boto3.client("s3")


def get_connection() -> Any:
    return db.connect()


def read_object(s3: Any, bucket: str, key: str) -> bytes | None:
    """Download an object. Returns None if it does not exist (permanent); raises S3ReadError if transient."""
    try:
        return s3.get_object(Bucket=bucket, Key=key)["Body"].read()
    except Exception as exc:  # boto raises ClientError/BotoCoreError; classify by error code
        code = getattr(exc, "response", {}).get("Error", {}).get("Code")
        if code in PERMANENT_S3_CODES:
            logger.error("S3 object not found: s3://%s/%s (%s)", bucket, key, code)
            return None
        raise S3ReadError(f"cannot read s3://{bucket}/{key}: {exc}") from exc


def lambda_handler(event: Any, context: Any = None) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "files_processed": 0, "files_failed": 0,
        "records_total": 0, "records_accepted": 0, "records_rejected": 0,
        "inserted": 0, "duplicates": 0, "alerts": 0,
    }
    try:
        targets = parse_s3_event(event)
    except InvalidEventError as exc:
        logger.error("INVALID_EVENT: %s", exc)
        summary["error"] = "INVALID_EVENT"
        return summary

    thresholds = load_thresholds()
    s3 = get_s3_client()
    conn = None
    try:
        for bucket, key in targets:
            logger.info("Processing s3://%s/%s", bucket, key)
            body = read_object(s3, bucket, key)  # S3ReadError propagates (transient)
            if body is None:
                summary["files_failed"] += 1
                continue
            try:
                records = parse_telemetry_body(body)
            except InvalidPayloadError as exc:
                logger.error("INVALID_PAYLOAD s3://%s/%s: %s", bucket, key, exc)
                summary["files_failed"] += 1
                continue

            results = process_batch(records, thresholds)
            if conn is None:
                conn = get_connection()  # DatabaseError propagates (transient)
            stats = db.save_results(conn, results)

            accepted = sum(r.status == ACCEPTED for r in results)
            rejected = sum(r.status == REJECTED for r in results)
            summary["files_processed"] += 1
            summary["records_total"] += len(results)
            summary["records_accepted"] += accepted
            summary["records_rejected"] += rejected
            summary["inserted"] += stats.inserted
            summary["duplicates"] += stats.duplicates
            summary["alerts"] += stats.alerts_inserted + stats.unlinked_alerts_inserted
            logger.info(
                "Done s3://%s/%s: total=%d accepted=%d rejected=%d inserted=%d duplicates=%d alerts=%d",
                bucket, key, len(results), accepted, rejected, stats.inserted, stats.duplicates,
                stats.alerts_inserted + stats.unlinked_alerts_inserted,
            )
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:  # never mask the real error
                logger.warning("Error closing DB connection", exc_info=True)

    logger.info("Summary: %s", json.dumps(summary))
    return summary
