#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${CERTIFICATE_ARN:?Set the ACM certificate ARN for the test hostname}"
npx --yes aws-cdk@2 deploy --parameters "CertificateArn=$CERTIFICATE_ARN" --outputs-file cdk-outputs.json
value() { python -c 'import json,sys;print(json.load(open("cdk-outputs.json"))["InsightAgent"][sys.argv[1]])' "$1"; }
cluster=$(value Cluster)
task=$(aws ecs run-task --cluster "$cluster" --task-definition "$(value InitTaskArn)" --launch-type FARGATE --network-configuration "awsvpcConfiguration={subnets=[$(value Subnets)],securityGroups=[$(value Group)]}" --query 'tasks[0].taskArn' --output text)
aws ecs wait tasks-stopped --cluster "$cluster" --tasks "$task"
test "$(aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --query 'tasks[0].containers[0].exitCode' --output text)" = 0
echo "Point your certificate hostname at $(value LoadBalancer). Retrieve the API key from $(value WorkspaceKeyArn)."
