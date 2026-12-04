# EC2 instance role + profile (manual, PowerShell). IAM is free.
# STATUS: executed by the user and VERIFIED on 2026-12-04.
# Least privilege: AmazonSSMManagedInstanceCore (Session Manager, no SSH), s3:GetObject on <bucket>/deploy/*,
#                  s3:PutObject on <bucket>/raw/*, ssm:GetParameter on parameter/telemetry/* only.
# Delete path: 96_delete_ec2.ps1 (to be written with the EC2 batch)
$REGION = "ap-southeast-2"
$BUCKET = $env:S3_BUCKET_NAME
@"
{ "Version": "2012-10-17", "Statement": [ { "Effect": "Allow", "Principal": { "Service": "ec2.amazonaws.com" }, "Action": "sts:AssumeRole" } ] }
"@ | Set-Content -Encoding ascii ec2-trust.json
aws iam create-role --role-name telemetry-api-role --assume-role-policy-document file://ec2-trust.json --tags Key=Project,Value=vehicle-telemetry --query "Role.RoleName" --output text
aws iam attach-role-policy --role-name telemetry-api-role --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
$ACCT = aws sts get-caller-identity --query Account --output text
@"
{ "Version": "2012-10-17", "Statement": [
  { "Sid": "ReadDeployPackages", "Effect": "Allow", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::$BUCKET/deploy/*" },
  { "Sid": "GeneratorWritesRaw",  "Effect": "Allow", "Action": "s3:PutObject", "Resource": "arn:aws:s3:::$BUCKET/raw/*" },
  { "Sid": "ReadOwnSecrets",      "Effect": "Allow", "Action": "ssm:GetParameter", "Resource": "arn:aws:ssm:${REGION}:${ACCT}:parameter/telemetry/*" } ] }
"@ | Set-Content -Encoding ascii ec2-inline.json
aws iam put-role-policy --role-name telemetry-api-role --policy-name telemetry-api-access --policy-document file://ec2-inline.json
Remove-Variable ACCT
aws iam create-instance-profile --instance-profile-name telemetry-api-profile --tags Key=Project,Value=vehicle-telemetry --query "InstanceProfile.InstanceProfileName" --output text
aws iam add-role-to-instance-profile --instance-profile-name telemetry-api-profile --role-name telemetry-api-role
Remove-Item ec2-trust.json, ec2-inline.json
