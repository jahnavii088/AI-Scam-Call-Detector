# AWS deployment runbook

The deployment files are a starting point. CloudFormation passed local cfn-lint. The stack, Docker images, HTTPS, IAM, email and hosted services have not been tested on AWS. This creates billable resources. The budget notification covers account spending and does not cap costs. A continuously running EC2 instance and Atlas cluster may exceed the student budget. Review costs and shut down the stack after the demo.

## Provision

Use an AWS account with permission to create the resources in [aws.yml](../infrastructure/aws.yml). Supply a VPC, a public subnet with internet access and a separately provisioned Atlas cluster. Use a domain you control. The template creates a public EC2 instance with an encrypted EBS disk, a private encrypted S3 bucket, IAM instance role, managed credentials, EC2 status alarm, notification topic and an account budget of USD 20 per month. Spend email triggers above 80%. Choose a region offering the instance types in the template.

```sh
aws cloudformation deploy --template-file infrastructure/aws.yml \
  --stack-name callsentry --capabilities CAPABILITY_IAM \
  --parameter-overrides Vpc="$VPC" PublicSubnet="$PUBLIC_SUBNET" \
    AtlasUriSecretArn="$ATLAS_URI_SECRET_ARN" Site="$DOMAIN" Email="$ALERT_EMAIL"
aws cloudformation describe-stacks --stack-name callsentry --query 'Stacks[0].Outputs'
```

Before provisioning, create a Secrets Manager secret in the same region containing the runtime Atlas SRV URI as plain text. Supply its ARN as ATLAS_URI_SECRET_ARN. Initialize the database separately from an authorized administrator host using the [MongoDB guide](MONGODB.md). Restrict Atlas network access to the application egress IP and specific administrator addresses. Update the access list if the instance IP changes.

Point the domain A record at the returned public IP. Confirm the SNS email subscription. Public IP changes on stop/start require a DNS update. Use Systems Manager Session Manager for access. The instance opens only ports 80 and 443 inbound. Allow time for installation to finish.

## First boot

Connect using the returned instance ID and switch to root. The user data installs Docker Engine and Git. Install the Docker Compose v2 CLI plugin for Linux x86_64 from an approved package source and verify its checksum. Check out a reviewed revision **containing this implementation**. The upstream planning commit alone cannot run these steps. Configure read-only repository access separately if private.

```sh
docker compose version
git clone "$REPOSITORY_URL" /opt/callsentry
cd /opt/callsentry
git checkout --detach "$REVIEWED_SHA"
bash infrastructure/configure-host.sh
docker compose config -q
docker compose up -d --build
docker compose ps
docker compose logs --tail 60 migrate api worker beat web
```

configure-host.sh reads the signing key and runtime Atlas URI from Secrets Manager using the instance role and writes a root-only .env. Keep the initialization account off this host. Rotate credentials by updating the secrets, regenerating configuration and recreating containers. The worker uses concurrency one. Redis has no published host port.

The Caddy container obtains a certificate for SITE_ADDRESS. Secure cookie mode requires a working HTTPS domain. Use the exact HTTPS origin in the S3 bucket CORS settings. Verify the initial model download from the worker or pre-cache the weights under the shared data volume. A 4 GB host may need reduced MAX_SECONDS for longer recordings.

## Validate and maintain

From a trusted machine with backend dependencies, run the synthetic smoke test. It registers a temporary account and deletes it at the end. If a connection fails during cleanup, remove the test account after recovery.

```sh
curl --fail "https://$DOMAIN/api/health"
BASE_URL="https://$DOMAIN" python tests/smoke.py
```

Confirm a private object cannot be read without a signature. Verify the seven-day lifecycle policy, Beat cleanup logs and status alarm delivery. Confirm cookie flags and check that timestamps play in the browser under S3 CORS. Record retention and backup rules before accepting any user data. The sample alarm covers instance status only. Configure additional application latency, disk usage, worker failures and queue depth alerts before a wider rollout. Keep access logs free of tokens and transcripts.

## CI and deployment

The GitHub Actions workflow verifies Python tests, frontend build, Compose configuration, MongoDB replica set initialization and browser tests. Manual dispatch on main additionally uses the production environment. Set AWS_REGION, INSTANCE_ID and SITE_URL as environment variables and AWS_ROLE as an environment secret. Restrict the OIDC trust to this repository and environment. Permit only SSM SendCommand on the chosen instance and AWS-RunShellScript, and GetCommandInvocation for status. Protect the production environment with review. Commands run with host privileges. The deployment updates the existing checkout to the selected commit and refreshes the generated configuration. Persist optional SMTP and AI settings in a separate secrets mechanism before enabling automated deployment because configure-host.sh rewrites .env.

To roll back, check out the last reviewed SHA and rebuild after confirming schema compatibility. Check Atlas backup coverage before schema changes. To retire the stack, remove test accounts, empty the recording bucket after confirming data deletion, then delete the CloudFormation stack. The independently managed Atlas cluster and URI secret survive stack deletion. Review retained snapshots, backups, secrets and DNS separately for storage charges and deletion requirements.
