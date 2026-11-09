# Phase 5 - raw telemetry S3 bucket (manual, PowerShell).
# STATUS: executed by the user and configuration VERIFIED on 2026-11-09 (BPA, SSE-S3, versioning, lifecycle, location).
# Cost: S3 only (a few cents/month at this scale). Cleanup: 99_delete_s3_bucket.ps1
# Run from an empty scratch folder; it writes two temporary JSON files (deleted at the end).

$REGION = "ap-southeast-2"
$BUCKET = "vehicle-telemetry-raw-" + (Get-Random -Minimum 10000000 -Maximum 99999999)
Write-Host "Bucket name: $BUCKET"

# 1. Create the bucket (locations other than us-east-1 need a LocationConstraint).
aws s3api create-bucket --bucket $BUCKET --region $REGION --create-bucket-configuration LocationConstraint=$REGION

# 2. Block ALL public access.
aws s3api put-public-access-block --bucket $BUCKET --region $REGION --public-access-block-configuration "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

# 3. Default encryption: SSE-S3 (AES256). JSON goes through a file because PowerShell mangles inline JSON quotes.
@"
{ "Rules": [ { "ApplyServerSideEncryptionByDefault": { "SSEAlgorithm": "AES256" } } ] }
"@ | Set-Content -Encoding ascii encryption.json
aws s3api put-bucket-encryption --bucket $BUCKET --region $REGION --server-side-encryption-configuration file://encryption.json

# 4. Versioning.
aws s3api put-bucket-versioning --bucket $BUCKET --region $REGION --versioning-configuration Status=Enabled

# 5. Lifecycle: abort stale multipart uploads (7d), expire raw/ after 90d, expire old versions after 30d, clean delete markers.
@"
{
  "Rules": [
    { "ID": "abort-incomplete-multipart", "Status": "Enabled", "Filter": { "Prefix": "" },
      "AbortIncompleteMultipartUpload": { "DaysAfterInitiation": 7 } },
    { "ID": "expire-raw-90d", "Status": "Enabled", "Filter": { "Prefix": "raw/" },
      "Expiration": { "Days": 90 } },
    { "ID": "expire-noncurrent-versions-30d", "Status": "Enabled", "Filter": { "Prefix": "" },
      "NoncurrentVersionExpiration": { "NoncurrentDays": 30 } },
    { "ID": "remove-expired-delete-markers", "Status": "Enabled", "Filter": { "Prefix": "" },
      "Expiration": { "ExpiredObjectDeleteMarker": true } }
  ]
}
"@ | Set-Content -Encoding ascii lifecycle.json
aws s3api put-bucket-lifecycle-configuration --bucket $BUCKET --region $REGION --lifecycle-configuration file://lifecycle.json

Remove-Item encryption.json, lifecycle.json

# 6. Remember the (non-secret) bucket name across PowerShell windows.
[Environment]::SetEnvironmentVariable("S3_BUCKET_NAME", $BUCKET, "User")

# ---- Verification (read-only) ----
aws s3api get-public-access-block --bucket $BUCKET --region $REGION
aws s3api get-bucket-encryption --bucket $BUCKET --region $REGION
aws s3api get-bucket-versioning --bucket $BUCKET --region $REGION
aws s3api get-bucket-lifecycle-configuration --bucket $BUCKET --region $REGION --query "Rules[].{ID:ID,Status:Status}"
aws s3api get-bucket-location --bucket $BUCKET
