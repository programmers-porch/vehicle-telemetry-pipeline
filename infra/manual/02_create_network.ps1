# Phase 6/7 stage 1 - networking for private RDS + VPC Lambda (manual, PowerShell). ALL FREE resources.
# STATUS: written 2026-12-04; NOT VERIFIED until the user reports the verification output.
# Creates: 2 security groups, 1 DB subnet group, 1 S3 gateway endpoint (no NAT Gateway, no public IPs).
# Delete path: 98_delete_network.ps1 (run only AFTER the RDS instance and Lambdas are deleted).

$REGION = "ap-southeast-2"
$VPC = aws ec2 describe-vpcs --region $REGION --filters Name=isDefault,Values=true --query "Vpcs[0].VpcId" --output text
Write-Host "Default VPC: $VPC"

# 1. Security groups. New SGs allow all outbound by default; neither allows any inbound except the rule below.
$LAMBDA_SG = aws ec2 create-security-group --group-name telemetry-lambda-sg --description "Telemetry ETL Lambda (no inbound)" --vpc-id $VPC --region $REGION --tag-specifications "ResourceType=security-group,Tags=[{Key=Project,Value=vehicle-telemetry}]" --query GroupId --output text
$RDS_SG = aws ec2 create-security-group --group-name telemetry-rds-sg --description "Telemetry RDS: 5432 from Lambda SG only" --vpc-id $VPC --region $REGION --tag-specifications "ResourceType=security-group,Tags=[{Key=Project,Value=vehicle-telemetry}]" --query GroupId --output text
# Only members of the Lambda SG may reach PostgreSQL.
aws ec2 authorize-security-group-ingress --group-id $RDS_SG --protocol tcp --port 5432 --source-group $LAMBDA_SG --region $REGION

# 2. DB subnet group across the default VPC's subnets (RDS requires subnets in >= 2 AZs).
$SUBNET_LIST = (aws ec2 describe-subnets --region $REGION --filters Name=vpc-id,Values=$VPC --query "Subnets[].SubnetId" --output text) -split "\s+" | Where-Object { $_ }
aws rds create-db-subnet-group --db-subnet-group-name telemetry-db-subnets --db-subnet-group-description "Telemetry RDS subnets (default VPC)" --subnet-ids $SUBNET_LIST --region $REGION --tags Key=Project,Value=vehicle-telemetry

# 3. S3 gateway endpoint (free) so a Lambda inside the VPC can read S3 without a NAT Gateway.
$RT = aws ec2 describe-route-tables --region $REGION --filters Name=vpc-id,Values=$VPC Name=association.main,Values=true --query "RouteTables[0].RouteTableId" --output text
aws ec2 create-vpc-endpoint --vpc-id $VPC --service-name com.amazonaws.ap-southeast-2.s3 --vpc-endpoint-type Gateway --route-table-ids $RT --region $REGION --tag-specifications "ResourceType=vpc-endpoint,Tags=[{Key=Project,Value=vehicle-telemetry}]"

# ---- Verification (read-only) ----
aws ec2 describe-security-groups --region $REGION --filters Name=group-name,Values=telemetry-lambda-sg,telemetry-rds-sg --query "SecurityGroups[].{Name:GroupName,Ingress:IpPermissions[].{Port:FromPort,FromGroups:UserIdGroupPairs[].GroupId}}" --output json
aws rds describe-db-subnet-groups --db-subnet-group-name telemetry-db-subnets --region $REGION --query "DBSubnetGroups[].{Name:DBSubnetGroupName,Status:SubnetGroupStatus,Azs:Subnets[].SubnetAvailabilityZone.Name}" --output json
aws ec2 describe-vpc-endpoints --region $REGION --filters Name=service-name,Values=com.amazonaws.ap-southeast-2.s3 --query "VpcEndpoints[].{Type:VpcEndpointType,State:State}" --output json
