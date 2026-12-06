# AWS testing deployment

Use a dedicated test AWS account, a bootstrapped CDK environment, Docker, Node, Python 3.11+, the AWS CLI, and a regional ACM certificate for a DNS name you control. Install the packages in requirements.txt from this directory. Run `npx aws-cdk@2 synth` to inspect the template.

Set CERTIFICATE_ARN, then run `bash deploy.sh`. CDK builds and publishes container assets to the bootstrap ECR repository. The stack provisions a VPC, NAT gateway, Fargate service, encrypted model volume, HTTPS application load balancer, RDS instance, Secrets Manager entries and CloudWatch logs. The one-off initialization task installs pgvector and the database roles. Use the reported DNS target and secret ARN to access the service.

Fresh RDS contains empty shop data. Load the Olist CSVs from a host or task with private database connectivity before testing SQL analytics. Upload licensed documents through the frontend. Local Compose uses the same schema.

Run `bash teardown.sh` to destroy this test stack, including its database and model volume. The shared CDK bootstrap stack and its ECR assets have an independent lifecycle. Cloud resources incur AWS charges.
