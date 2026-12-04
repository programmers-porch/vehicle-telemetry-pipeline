#!/bin/bash
# EC2 first-boot script (passed as --user-data). Contains NO secrets and no bucket name:
# everything is read from SSM Parameter Store (/telemetry/*) using the instance role.
set -euo pipefail
exec > >(tee -a /var/log/telemetry-bootstrap.log) 2>&1
export AWS_DEFAULT_REGION=ap-southeast-2

dnf install -y python3.12 python3.12-pip unzip
BUCKET="$(aws ssm get-parameter --name /telemetry/bucket --query Parameter.Value --output text)"

install -d -o ec2-user -g ec2-user /opt/telemetry
cd /opt/telemetry
aws s3 cp "s3://${BUCKET}/deploy/api.zip" api.zip
aws s3 cp "s3://${BUCKET}/deploy/generator.zip" generator.zip
unzip -oq api.zip -d api
unzip -oq generator.zip -d generator
python3.12 -m venv venv
venv/bin/pip install -q -r api/requirements.txt

# --- API launcher: secrets are fetched into the process environment only, never written to disk ---
cat > run_api.sh <<'SCRIPT'
#!/bin/bash
set -euo pipefail
export AWS_DEFAULT_REGION=ap-southeast-2
get() { aws ssm get-parameter --with-decryption --name "$1" --query Parameter.Value --output text; }
DB_HOST="$(get /telemetry/db_host)"
DB_PASSWORD="$(get /telemetry/db_password)"
API_KEY="$(get /telemetry/api_key)"
export DB_HOST DB_PASSWORD API_KEY DB_PORT=5432 DB_NAME=telemetry DB_USER=telemetry_admin
cd /opt/telemetry/api
exec /opt/telemetry/venv/bin/uvicorn app:app --host 0.0.0.0 --port 8000
SCRIPT

# --- Generator launcher: run_generator.sh [batches]  (generates locally, uploads to raw/ -> triggers the ETL Lambda) ---
cat > run_generator.sh <<'SCRIPT'
#!/bin/bash
set -euo pipefail
export AWS_DEFAULT_REGION=ap-southeast-2
BUCKET="$(aws ssm get-parameter --name /telemetry/bucket --query Parameter.Value --output text)"
OUT="$(mktemp -d)"
/opt/telemetry/venv/bin/python /opt/telemetry/generator/generator.py --batches "${1:-1}" --output-dir "$OUT"
# cp (PutObject only), NOT sync: the role deliberately has no s3:ListBucket (least privilege)
aws s3 cp "$OUT/raw" "s3://${BUCKET}/raw" --recursive --only-show-errors
rm -rf "$OUT"
SCRIPT
chmod +x run_api.sh run_generator.sh
chown -R ec2-user:ec2-user /opt/telemetry

cat > /etc/systemd/system/telemetry-api.service <<'UNIT'
[Unit]
Description=Vehicle Telemetry API
After=network-online.target
Wants=network-online.target

[Service]
User=ec2-user
ExecStart=/opt/telemetry/run_api.sh
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now telemetry-api
echo "bootstrap complete"
