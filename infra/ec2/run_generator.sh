#!/bin/bash
set -euo pipefail
export AWS_DEFAULT_REGION=ap-southeast-2
BUCKET="$(aws ssm get-parameter --name /telemetry/bucket --query Parameter.Value --output text)"
OUT="$(mktemp -d)"
/opt/telemetry/venv/bin/python /opt/telemetry/generator/generator.py --batches "${1:-1}" --output-dir "$OUT"
# cp (PutObject only), NOT sync: the role deliberately has no s3:ListBucket (least privilege)
aws s3 cp "$OUT/raw" "s3://${BUCKET}/raw" --recursive --only-show-errors
rm -rf "$OUT"
