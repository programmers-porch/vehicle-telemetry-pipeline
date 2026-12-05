# Deletes the EC2 stack: instance, API security group (+ RDS rule), instance profile/role, SSM parameters.
# STATUS: executed by the user on 2026-12-05 ~12:57 IST; every step completed without errors (instance terminated, API SG + RDS rule removed, role/profile removed, 4 SSM parameters deleted).
# Independent read-only re-checks (describe-instances/volumes/security-groups/roles/parameters) were not pasted. Requires typing DELETE.
# Does NOT touch RDS, Lambda, S3, or the Lambda/RDS security groups (see 97/98/99).
$REGION = "ap-southeast-2"
if ((Read-Host "Type DELETE to remove the EC2 stack") -ne "DELETE") { Write-Host "Cancelled."; return }

$IID = aws ec2 describe-instances --region $REGION --filters Name=tag:Name,Values=telemetry-api Name=instance-state-name,Values=pending,running,stopping,stopped --query "Reservations[].Instances[].InstanceId" --output text
if ($IID) { aws ec2 terminate-instances --region $REGION --instance-ids $IID --query "TerminatingInstances[].CurrentState.Name" --output text
            aws ec2 wait instance-terminated --region $REGION --instance-ids $IID }

$VPC    = aws ec2 describe-vpcs --region $REGION --filters Name=isDefault,Values=true --query "Vpcs[0].VpcId" --output text
$API_SG = aws ec2 describe-security-groups --region $REGION --filters Name=vpc-id,Values=$VPC Name=group-name,Values=telemetry-api-sg --query "SecurityGroups[0].GroupId" --output text
$RDS_SG = aws ec2 describe-security-groups --region $REGION --filters Name=vpc-id,Values=$VPC Name=group-name,Values=telemetry-rds-sg --query "SecurityGroups[0].GroupId" --output text
if ($API_SG -ne "None") {
    aws ec2 revoke-security-group-ingress --region $REGION --group-id $RDS_SG --protocol tcp --port 5432 --source-group $API_SG --output off
    aws ec2 delete-security-group --region $REGION --group-id $API_SG
}

aws iam remove-role-from-instance-profile --instance-profile-name telemetry-api-profile --role-name telemetry-api-role
aws iam delete-instance-profile --instance-profile-name telemetry-api-profile
aws iam delete-role-policy --role-name telemetry-api-role --policy-name telemetry-api-access
aws iam detach-role-policy --role-name telemetry-api-role --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
aws iam delete-role --role-name telemetry-api-role

aws ssm delete-parameters --region $REGION --names /telemetry/db_password /telemetry/api_key /telemetry/db_host /telemetry/bucket --query "DeletedParameters" --output json
Write-Host "EC2 stack removed. RDS is still running: use 97/98/99 and the RDS delete steps when finished."
