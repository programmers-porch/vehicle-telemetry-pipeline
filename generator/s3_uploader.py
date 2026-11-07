"""Upload generated telemetry batches to S3.

Credentials come from the standard AWS chain (IAM role on EC2, or local
profile / env vars for development). Nothing is hard-coded.

STATUS: implemented, NOT yet executed against AWS.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import random
import time
from datetime import datetime, timezone
from typing import Any, Optional

from generator import build_s3_key, generate_batch, initial_fleet, VEHICLE_IDS

logger = logging.getLogger("s3_uploader")


def upload_batch(s3_client: Any, bucket: str, batch: list[dict[str, Any]], timestamp: datetime) -> str:
    """Upload one batch as a JSON object; returns the S3 key."""
    key = build_s3_key(timestamp)
    body = json.dumps(batch).encode("utf-8")
    s3_client.put_object(Bucket=bucket, Key=key, Body=body, ContentType="application/json")
    logger.info("Uploaded %d readings to s3://%s/%s", len(batch), bucket, key)
    return key


def main(argv: Optional[list[str]] = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Generate telemetry and upload it to S3.")
    parser.add_argument("--bucket", default=os.getenv("S3_BUCKET_NAME"))
    parser.add_argument("--batches", type=int, default=1)
    parser.add_argument("--interval", type=float, default=60.0, help="Seconds between uploads")
    parser.add_argument("--anomaly-rate", type=float, default=float(os.getenv("GENERATOR_ANOMALY_RATE", "0.08")))
    args = parser.parse_args(argv)

    if not args.bucket:
        parser.error("Set --bucket or the S3_BUCKET_NAME environment variable")

    import boto3  # lazy import: not needed for local generation/tests
    from botocore.exceptions import BotoCoreError, ClientError

    s3 = boto3.client("s3", region_name=os.getenv("AWS_REGION"))
    rng = random.Random()
    fleet = initial_fleet(rng, VEHICLE_IDS)
    for i in range(args.batches):
        ts = datetime.now(timezone.utc)
        batch = generate_batch(fleet, rng, ts, args.anomaly_rate)
        try:
            upload_batch(s3, args.bucket, batch, ts)
        except (BotoCoreError, ClientError) as exc:
            logger.error("S3 upload failed (%s): %s", type(exc).__name__, exc)
            return 1
        if i < args.batches - 1:
            time.sleep(args.interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
