# SmartScale | AWS cloud document workspace

A functional portfolio application for the SmartScale multi-AZ AWS infrastructure project. Users can register, sign in, view their private workspace, upload documents/images/videos, download and delete their own files, and sign out. A serving-host label helps demonstrate ALB routing. The responsive UI includes a landing page and architecture overview.

## Local demo (no AWS account required)

Use Python 3.11+ from the project directory. Install dependencies and start the server:

```sh
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 in a browser. Register a synthetic account, use a password of at least 12 characters, sign in and upload a harmless test file. Data persists under `data/` (SQLite + local files). Never use real sensitive documents in the demo. Stop with Ctrl+C. Delete `data/` only when you want to erase demo records. No cloud API requests occur in local mode. For an AWS account or paid deployment, obtain appropriate account authorization and budget approval.

## AWS mode: us-east-1

Create the infrastructure described in the architecture project. The application does not itself provision infrastructure or trigger scaling. ALB and ASG independently handle traffic and lifecycle.

1. VPC `smartscale-vpc` (10.0.0.0/16), two public subnets for internet-facing ALB and two private subnets for EC2 across us-east-1a/b. Private route tables use NAT for external services and S3/DynamoDB gateway endpoints for storage. No EC2 public IP or public SSH. Use Session Manager. ALB allows 443 from internet; port 80 redirects to 443. EC2 allows 80 from ALB security group only.
2. Create on-demand DynamoDB tables with **string** keys: `SmartScaleUsers` (`userId`), `SmartScaleDocuments` (`userId`, sort key `documentId`), `SmartScaleSessions` (`sessionId`). Enable point-in-time recovery and TTL `expiresAt` on sessions. The app uses a deterministic normalized-email hash as userId for atomic uniqueness. Passwords are scrypt hashes with unique salts. Session cookies carry opaque random tokens; only their hashes are stored in DynamoDB. Expiry is enforced by the app, even before TTL deletion.
3. Create private S3 buckets `smartscale-user-files-<unique>` and `smartscale-web-media-<unique>` in us-east-1. Block Public Access, enable default SSE-S3 encryption and versioning. Upload `static/hero.svg` to the media bucket as `images/hero.svg` (content type `image/svg+xml`). Keep media assets administrator-controlled. User uploads pass through the app with a 20 MB limit, then go to S3. Downloads are attachment-only via 5-minute presigned GET URLs; a URL is a bearer credential until expiry. No bucket CORS is needed for this server-mediated upload design. This intentionally differs from direct presigned uploads in the initial architecture; it is simpler for a working starter. Larger files should use constrained presigned POST uploads and verified completion. Do not restrict the bucket to the VPC endpoint alone if external clients must use signed URLs. S3 versioning retains older versions after deletion; configure retention/lifecycle and cleanup according to policy.
4. Create an EC2 IAM role with EC2 trust, `AmazonSSMManagedInstanceCore`, `CloudWatchAgentServerPolicy`, and a scoped custom policy from `deploy/iam-policy.example.json` (replace placeholders). Remove unused SNS/media permissions if disabled. No hardcoded credentials. Create an optional standard SNS topic `smartscale-client-updates`, confirm an authorized subscriber, and set its ARN. Application upload events are generic and contain no user/file details; leave the topic unset to avoid frequent alerts. Configure ASG launch/termination/failure and CloudWatch alarm notifications separately.
5. Launch Ubuntu 24.04 EC2 (t3.small as a starting point, 20 GiB encrypted gp3, IMDSv2, detailed monitoring). Copy/extract the source on the instance. From the project directory, run `sudo install -m 600 deploy/smartscale.env.example /etc/smartscale.env` and edit the values using `sudoedit /etc/smartscale.env`. Run `bash deploy/install.sh`. This installs NGINX, Python dependencies, systemd service, and starts the app. `curl http://127.0.0.1/health` should respond with status ok. HTTPS is required for authentication in AWS mode because cookies are Secure. Use a domain and ACM certificate in us-east-1.
6. Install the CloudWatch agent using the official Ubuntu instructions. Copy `deploy/cloudwatch-agent.json` to `/opt/aws/amazon-cloudwatch-agent/etc/smartscale.json`, then run `sudo /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl -a fetch-config -m ec2 -c file:/opt/aws/amazon-cloudwatch-agent/etc/smartscale.json -s`. Verify logs and memory/disk metrics. Configure log rotation and monitoring retention before production. From a CLI session authorized for CloudWatch Logs, create `/smartscale/application` if absent, then run `bash deploy/metric-filters.sh`. These filters count successful logins, failed logins, registration, upload, download authorization, request and error events across instances. Request counts are not unique users. Real active/unique users need a separate deduplication pipeline or consent-aware RUM. Successful download completion is not measured by the app; use S3 request logs/metrics if needed. Use ALB RequestCount for infrastructure scaling.
7. Create a custom AMI from the configured master EC2 after verifying startup, removing logs and any temporary artifacts. No demo data, credentials or personal records should be baked into the image. Create launch template with role, security group, AMI, no public IP, and encrypted storage. Create target group HTTP:80 health path `/health`, success 200, deregistration delay 300s. `/health` is a process readiness check, not a dependency check; monitor DynamoDB/S3 separately. Create ALB in public subnets, attach target group. Create ASG in private subnets, min 2, desired 2, max 6, enable ELB health checks, 300s grace, 180s warmup, group metrics. Add step scaling +1 when average CPU >65% for 3 minutes and -1 below 30% for 10 minutes. Treat thresholds as test values. Configure SNS and CloudWatch alarms for critical CPU, health, latency, 5XX, DynamoDB throttling, capacity, and recovery.
8. Verify the application from the HTTPS ALB domain. Test using synthetic data only. Confirm records and files, refresh dashboard to observe hosts, test controlled traffic in your authorized environment and verify that sessions survive instance replacement. Configure AWS Budgets before deployment; terminate resources when finished.

## Local verification

`python -m unittest discover -s tests -v` (requires `httpx`; install `python -m pip install httpx` if needed). Tests cover local registration, login, duplicate account, CSRF, upload/download/delete, cross-account access denial, logout and disallowed extensions. AWS calls are not live-tested. The app is a portfolio starter, not a certified production system: before public release add WAF rate limiting, verified email/account recovery, MFA or Cognito, malware scanning/quarantine, quotas, observability, secret/credential governance, dependency scanning, log rotation, orphan-file cleanup/reconciliation, privacy review and load/failure testing. Upload/delete spans S3 and DynamoDB and is not transactional; network failures may require reconciliation. SNS publication is best-effort and not a guaranteed delivery mechanism. A shared private workspace does not mean S3 signed URLs can be revoked immediately. No unique-visitor dashboard or live AWS resource management is built into the user UI; CloudWatch is the operations console.

## Official references

- https://docs.aws.amazon.com/boto3/latest/guide/s3-presigned-urls.html
- https://docs.aws.amazon.com/boto3/latest/reference/services/dynamodb/table/put_item.html
- https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Install-CloudWatch-Agent.html
- https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-simple-step.html
- https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html
- https://fastapi.tiangolo.com/deployment/
