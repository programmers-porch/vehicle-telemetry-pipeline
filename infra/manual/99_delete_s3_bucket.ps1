# DESTRUCTIVE: permanently deletes the telemetry bucket and EVERYTHING in it (all object versions and delete markers).
# STATUS: written 2026-11-09; NOT VERIFIED. Requires explicit user confirmation before running.
# Re-run if the bucket held more than 1000 versions (list-object-versions returns at most 1000 per call).

$REGION = "ap-southeast-2"
$BUCKET = $env:S3_BUCKET_NAME
if (-not $BUCKET) { throw "Set `$BUCKET (or S3_BUCKET_NAME) first." }
Write-Host "About to DELETE bucket $BUCKET and all its contents."
$answer = Read-Host "Type the bucket name to confirm"
if ($answer -ne $BUCKET) { throw "Confirmation did not match; nothing deleted." }

$out = aws s3api list-object-versions --bucket $BUCKET --region $REGION --output json | ConvertFrom-Json
foreach ($x in (@($out.Versions) + @($out.DeleteMarkers))) {
    if ($x) { aws s3api delete-object --bucket $BUCKET --key $x.Key --version-id $x.VersionId --region $REGION | Out-Null }
}
aws s3api delete-bucket --bucket $BUCKET --region $REGION
[Environment]::SetEnvironmentVariable("S3_BUCKET_NAME", $null, "User")
