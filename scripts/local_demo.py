"""Local demo: generate telemetry, run it through the real ETL code, store it in PostgreSQL.

This is the same validate -> transform -> alert -> save path the Lambda runs, minus S3.
Database settings come from the DB_* environment variables (see .env.example).

    python scripts/local_demo.py --batches 5 --anomaly-rate 0.25 --seed 42
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for sub in ("etl", "generator"):  # generator dir first on the path so `import generator` finds generator.py
    sys.path.insert(0, str(ROOT / sub))

import db  # noqa: E402
import generator  # noqa: E402
import transformer  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--batches", type=int, default=5, help="number of files to generate (one reading per vehicle each)")
    p.add_argument("--anomaly-rate", type=float, default=0.25, help="share of readings made abnormal (demo default is high)")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)

    rng = random.Random(args.seed)
    fleet = generator.initial_fleet(rng, generator.VEHICLE_IDS)
    start = datetime.now(timezone.utc)
    totals = {"files": 0, "records": 0, "accepted": 0, "rejected": 0, "inserted": 0, "duplicates": 0, "alerts": 0}

    with tempfile.TemporaryDirectory() as tmp:
        for i in range(args.batches):
            ts = datetime.fromtimestamp(start.timestamp() + i * 60, tz=timezone.utc)
            path = generator.write_batch_to_file(generator.generate_batch(fleet, rng, ts, args.anomaly_rate), ts, tmp)
            key = path.relative_to(tmp).as_posix()  # same layout as the S3 key

            results = transformer.process_batch(json.loads(path.read_text(encoding="utf-8")))
            rejected = [r for r in results if r.status == transformer.REJECTED]
            conn = db.connect()
            try:
                stats = db.save_results(conn, results)
            finally:
                conn.close()

            alerts = stats.alerts_inserted + stats.unlinked_alerts_inserted
            print(f"{key}: records={len(results)} accepted={len(results) - len(rejected)} rejected={len(rejected)} "
                  f"inserted={stats.inserted} duplicates={stats.duplicates} alerts={alerts}")
            for r in rejected:
                print(f"    rejected: {r.errors[0] if r.errors else 'unknown'}")
            totals["files"] += 1
            totals["records"] += len(results)
            totals["accepted"] += len(results) - len(rejected)
            totals["rejected"] += len(rejected)
            totals["inserted"] += stats.inserted
            totals["duplicates"] += stats.duplicates
            totals["alerts"] += alerts

    print("Summary " + " ".join(f"{k}={v}" for k, v in totals.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
