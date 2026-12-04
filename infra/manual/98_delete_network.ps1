# Deletes the networking created by 02_create_network.ps1 (all free resources, but deletion is irreversible).
# STATUS: written 2026-12-04; NOT VERIFIED. Run only AFTER the RDS instance and the Lambda functions are deleted,
# otherwise AWS refuses (security groups / subnet group are still in use).

$REGION = "ap-southeast-2"
$VPC = aws ec2 describe-vpcs --region $REGION --filters Name=isDefault,Values=true --query "Vpcs[0].VpcId" --output text

$EP = aws ec2 describe-vpc-endpoints --region $REGION --filters Name=service-name,Values=com.amazonaws.ap-southeast-2.s3 Name=tag:Project,Values=vehicle-telemetry --query "VpcEndpoints[].VpcEndpointId" --output text
if ($EP) { aws ec2 delete-vpc-endpoints --vpc-endpoint-ids ($EP -split "\s+") --region $REGION }

aws rds delete-db-subnet-group --db-subnet-group-name telemetry-db-subnets --region $REGION

# RDS SG first: its ingress rule references the Lambda SG.
$RDS_SG = aws ec2 describe-security-groups --region $REGION --filters Name=vpc-id,Values=$VPC Name=group-name,Values=telemetry-rds-sg --query "SecurityGroups[0].GroupId" --output text
$LAMBDA_SG = aws ec2 describe-security-groups --region $REGION --filters Name=vpc-id,Values=$VPC Name=group-name,Values=telemetry-lambda-sg --query "SecurityGroups[0].GroupId" --output text
if ($RDS_SG -ne "None") { aws ec2 delete-security-group --group-id $RDS_SG --region $REGION }
if ($LAMBDA_SG -ne "None") { aws ec2 delete-security-group --group-id $LAMBDA_SG --region $REGION }
