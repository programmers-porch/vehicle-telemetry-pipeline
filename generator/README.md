# Generator

Simulates telemetry for vehicles `VH001`–`VH005` and writes batches as JSON.

```bash
cd generator
python generator.py --batches 3 --seed 1 --output-dir output     # local files
python s3_uploader.py --bucket <bucket> --batches 3               # needs AWS credentials / IAM role
```

Files mirror the S3 layout `raw/YYYY/MM/DD/telemetry_HHMMSS.json`. `--anomaly-rate` (default 0.08)
controls how often a reading gets an abnormal value (negative speed, invalid GPS, RPM too high,
fuel/battery > 100%, extreme engine temperature).

The S3 uploader is implemented and unit-tested with a mocked client; it has not been run against real AWS.
