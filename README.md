# Moringa Capstone 6 — Resilient Container Platform & CI/CD

## Project overview

This project implements a containerized order-processing platform on AWS in the London region (`eu-west-2`). It separates the customer-facing web application from background processing and uses managed AWS services for messaging, persistence, caching, deployment automation, monitoring, and database backup.

**Repository:** https://github.com/fanuelodipo-cell/moringa-aws-devops-capstone

## Architecture

```mermaid
flowchart TD
    Client[Client] --> ALB[Application Load Balancer]
    ALB --> Web[ECS Fargate Web Service]
    Web --> DB[(RDS MySQL Multi-AZ)]
    Web --> Queue[Amazon SQS]
    Queue --> Worker[ECS Fargate Worker]
    Queue --> DLQ[Dead-letter queue]
    Worker --> DB
    Worker --> Redis[(ElastiCache Redis)]

    GitHub[GitHub main branch] --> Pipeline[CodePipeline]
    Pipeline --> Build[CodeBuild]
    Build --> ECR[Amazon ECR images]
    Pipeline --> Web
    Pipeline --> Worker

    Web --> Logs[CloudWatch]
    Worker --> Logs
    DB --> Backup[AWS Backup]
```

## Application workflow

1. A client submits an order through `POST /orders`.
2. The web application validates the request and stores the order in MySQL with status `QUEUED`.
3. The order ID is sent to the SQS worker queue.
4. The worker receives the message and updates the MySQL status to `PROCESSED`.
5. The worker caches the processed status in Redis for 24 hours.
6. The worker deletes the successfully processed SQS message.

The web application exposes `GET /health` for load-balancer health checks.

### API examples

Submit an order:

```bash
curl -X POST http://YOUR-ALB-DNS/orders \
  -H "Content-Type: application/json" \
  -d '{"item":"Sample order"}'
```

Check application health:

```bash
curl http://YOUR-ALB-DNS/health
```

A valid order submission returns HTTP `202` with an order ID and initial `QUEUED` status.

## AWS infrastructure

The deployed platform includes:

- Amazon ECS with AWS Fargate: `capstone6-resilient-cluster`
- Web service: `capstone6-web-service`, configured for two running tasks
- Worker service: `capstone6-worker-service`
- Application Load Balancer spanning two Availability Zones
- VPC public subnets in `eu-west-2a` and `eu-west-2b`
- Amazon RDS for MySQL with Multi-AZ enabled
- Amazon ElastiCache Redis with Multi-AZ and automatic failover enabled
- Amazon SQS worker queue and dead-letter queue
- Amazon ECR repositories: `capstone6-web` and `capstone6-worker`
- CloudWatch Container Insights and ECS application log groups

The infrastructure foundation template is `infrastructure/capstone6-core.yml`. The running environment also includes managed database and cache resources.

## CI/CD pipeline

Pipeline: `capstone6-resilient-pipeline`

The pipeline has three stages:

1. **Source:** retrieves the GitHub `main` branch.
2. **Build:** CodeBuild builds both Docker images and pushes them to ECR.
3. **Deploy:** ECS deployment actions update the web and worker services.

Configuration files:

- `pipeline/buildspec.yml`
- `pipeline/codebuild-project.json`
- `pipeline/codepipeline.json`
- `pipeline/codebuild-permissions.json`
- `pipeline/codepipeline-permissions.json`

The buildspec generates separate image-definition artifacts for the web and worker containers.

The latest verified pipeline execution before this documentation update was `ceed3ef9-1d12-4bd3-a47b-b564f53ce817`. Its Source, Build, DeployWebService, and DeployWorkerService actions succeeded.

Evidence:

- `evidence/cicd-pipeline-state.json`
- `evidence/cicd-ecs-deployments.json`

## Worker autoscaling

The worker ECS service has an Application Auto Scaling target configured with:

- Minimum tasks: 1
- Maximum tasks: 4
- Target metric: ECS service average CPU utilization
- Target utilization: 50%
- Scale-out cooldown: 60 seconds
- Scale-in cooldown: 180 seconds

The target-tracking policy is configured and enabled. During final verification, CPU utilization remained below the target and no scaling activities were recorded. An actual scale-out event has therefore **not** been demonstrated.

Evidence:

- `evidence/worker-scalable-target-final.json`
- `evidence/worker-scaling-policies-final.json`
- `evidence/worker-scaling-activities-final.json`
- `evidence/worker-queue-final.json`
- `evidence/worker-service-final.json`
- `evidence/worker-cpu-metrics.json`

## Backup and disaster recovery

An AWS Backup plan named `capstone6-rds-daily-backup` is configured for daily RDS backups with seven-day retention.

The final backup job completed successfully and produced an encrypted recovery point. The RDS database was listed as a protected resource.

Evidence:

- `evidence/backup-job-final-check.txt`
- `evidence/backup-recovery-points-final.json`
- `evidence/backup-protected-resources-final.json`
- `evidence/backup-snapshot-final.json`

A database restore test has **not** yet been performed.

### S3 static fallback

A dedicated bucket, `capstone6-static-failover-325657596892-eu-west-2`, was created. Static website hosting was configured and the `index.html` and `error.html` files were uploaded.

The bucket's public-access block remains enabled. Public access to the static website has not been established, so it is not yet a verified public failover endpoint.

### Route 53 limitation

No Route 53 hosted zone or registered domain was available during verification. Route 53 health checks and DNS failover routing have not been configured or demonstrated.

## Monitoring and logs

Container Insights is enabled on the ECS cluster.

CloudWatch log groups:

- `/ecs/capstone6-web`
- `/ecs/capstone6-worker`

CloudWatch ECS metrics can be used to inspect service CPU utilization and task behavior.

## Repository structure

```text
.
├── app/
│   ├── web/
│   │   ├── app.py
│   │   ├── Dockerfile
│   │   └── requirements.txt
│   └── worker/
│       ├── worker.py
│       ├── Dockerfile
│       └── requirements.txt
├── infrastructure/
│   └── capstone6-core.yml
├── pipeline/
│   ├── buildspec.yml
│   ├── codebuild-project.json
│   ├── codepipeline.json
│   └── IAM policy and trust-policy files
├── evidence/
├── failover-site/
└── README.md
```

The `evidence/` directory contains AWS CLI output files collected during implementation and verification.

## Deployment prerequisites

- AWS CLI configured for the target AWS account and `eu-west-2`
- Docker
- Permissions for ECS, ECR, IAM, RDS, SQS, ElastiCache, CodeBuild, CodePipeline, CloudWatch, and AWS Backup
- A GitHub repository connected to AWS CodePipeline

Review the existing AWS resources before deploying. Do not recreate resources that already exist or run a stack-creation command against an existing stack without checking its status.

## Security notes

- Never commit AWS credentials, access keys, database passwords, personal access tokens, or `.env` files.
- Use IAM roles for ECS tasks and deployment services.
- Restrict database and cache access through security groups.
- The current public application listener uses HTTP. HTTPS is not configured.

## Remaining validation

The following requirements remain incomplete or were not demonstrated in the final evidence collection:

- An actual worker scale-out and scale-in event.
- An RDS restore test.
- Public access to the S3 static fallback page.
- Route 53 health checks and DNS failover.
- HTTPS for the application endpoint.
