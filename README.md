# PulseLog — Real-Time Log Monitoring & Anomaly Alerting

PulseLog is a real-time log monitoring and anomaly alerting system built with **FastAPI, Python, React, Docker, and AWS**.

It ingests application logs, detects abnormal error rates and latency patterns, displays live monitoring data, archives CloudWatch log batches in Amazon S3, and sends structured alerts through Slack and Amazon SNS.

The project includes a local development environment and an AWS deployment using EC2, Docker Compose, CloudWatch Logs, Lambda, DynamoDB, S3, SNS, and Athena.

---

## 1. Project Architecture

### Local application architecture

```text
Log Generator
      |
      | HTTP POST /logs
      v
FastAPI Application
      |
      +------> SQLite Database
      |        Logs, Alerts, Configuration
      |
      +------> Anomaly Detector
      |        Error Rate
      |        Critical Rate
      |        P95 Latency
      |
      +------> Alert Service
      |        Cooldown and Deduplication
      |
      +------> Slack Notifier
      |
      +------> WebSocket Broadcaster
      |
      v
React Dashboard
      |
      +------> REST API
      +------> WebSocket Updates
      +------> Polling Fallback
```

### AWS deployment architecture

```text
                    EC2 Instance
                         |
                  Docker Compose
                         |
          +--------------+--------------+
          |              |              |
       FastAPI        Generator        Nginx
          |              |              |
          +--------------+              |
                         |              |
                         v              |
                  CloudWatch Logs       |
                         |              |
                         v              |
                CloudWatch Subscription|
                         |              |
                         v              |
                  AWS Lambda            |
                    /       \           |
                   /         \          |
                  v           v         |
                 S3        DynamoDB     |
             Log Archive   Cooldown     |
                  |           |         |
                  |           v         |
                  |         SNS         |
                  |           |         |
                  |           v         |
                  |       Email Alerts  |
                  |                     |
                  v                     |
                Athena                  |
             Log Analysis               |
                                        |
                              Cloudflare Quick Tunnel
                                        |
                                  HTTPS Dashboard
```

Additional notification path:

- FastAPI generates application-level anomaly alerts and sends them to Slack through an optional incoming webhook.
- CloudWatch Logs invokes Lambda with compressed log batches.
- Lambda archives batches in S3 and publishes cooldown-controlled SNS notifications for detected ERROR and CRITICAL events.
- A CloudWatch metric filter and alarm independently monitor ERROR events.

**Important:** This implementation uses CloudWatch Logs subscription delivery to Lambda. It does not use Kinesis Data Streams, Kinesis Firehose, or OpenSearch.

---

## 2. Features

### Backend

- FastAPI-based log ingestion API.
- Validated log payloads and duplicate log ID handling.
- SQLite persistence using SQLAlchemy.
- Sliding-window anomaly detection.
- High error-rate detection.
- High critical-rate detection.
- P95 latency spike detection.
- Global and per-service anomaly detection.
- Persistent alert history and cooldown-based deduplication.
- Configurable detection thresholds.
- Optional Slack notifications.
- Real-time WebSocket updates.
- Structured JSON application logging.
- Health and readiness endpoints.

### Frontend

- React and TypeScript monitoring dashboard.
- Real-time log monitoring.
- Service-level health information.
- Error and critical rate visualization.
- Response-time charts.
- Anomaly monitoring.
- Alert history and acknowledgement.
- Global alert-notification ON/OFF control with persistent storage.
- IST dashboard clock.
- Detection configuration management.
- System health and readiness information.
- Responsive dark interface.
- WebSocket updates with polling fallback.

### Cloud and DevOps

- Multi-stage Docker build.
- Docker Compose deployment.
- Separate AWS Compose configuration.
- AWS EC2 hosting.
- CloudWatch Logs integration.
- CloudWatch metric filters and alarms.
- Lambda-based log processing.
- S3 log archival.
- DynamoDB alert cooldown management.
- SNS email notifications.
- Athena historical log analysis.
- Nginx reverse proxy.
- Nginx Basic Authentication.
- Cloudflare Quick Tunnel for temporary HTTPS access.
- Git exclusions for environment secrets and private keys.

---

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI, Uvicorn |
| Validation | Pydantic 2, pydantic-settings |
| Database | SQLite, SQLAlchemy |
| Detection | Python sliding-window algorithm |
| Frontend | React 19, TypeScript, Vite |
| Styling | Tailwind CSS 4 |
| Data fetching | TanStack Query |
| Charts | Recharts |
| Real-time | WebSockets |
| Testing | pytest, Vitest, Testing Library |
| Containerization | Docker, Docker Compose |
| Reverse proxy | Nginx |
| Cloud compute | AWS EC2 |
| Cloud logging | Amazon CloudWatch Logs |
| Serverless processing | AWS Lambda |
| Object storage | Amazon S3 |
| NoSQL database | Amazon DynamoDB |
| Notifications | Amazon SNS, Slack Incoming Webhooks |
| Analytics | Amazon Athena |
| Secure temporary access | Cloudflare Quick Tunnel |

---

## 4. Project Structure

```text
real-time-log-monitor/
│
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── repository.py
│   ├── realtime.py
│   ├── logging_config.py
│   ├── time_utils.py
│   │
│   ├── api/
│   │   ├── logs.py
│   │   ├── alerts.py
│   │   ├── stats.py
│   │   ├── configuration.py
│   │   ├── system.py
│   │   └── websocket.py
│   │
│   ├── processor/
│   │   ├── detector.py
│   │   ├── alert_service.py
│   │   └── slack_notifier.py
│   │
│   └── log_generator/
│       └── generator.py
│
├── aws/
│   └── lambda/
│       └── lambda_function.py
│
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.ts
│
├── nginx/
│   └── default.conf
│
├── tests/
│
├── Dockerfile
├── compose.yaml
├── compose.aws.yaml
├── requirements.txt
├── requirements-dev.txt
├── .dockerignore
├── .gitignore
├── .env.example
└── README.md
```

Generated and sensitive files such as `.env`, `.htpasswd`, private keys, virtual environments, databases, and frontend dependencies are excluded from version control.

---

## 5. Local Setup and Execution

Run the commands from the project root.

### Prerequisites

- Python 3.12 or newer.
- Node.js 22.
- npm.
- Git.

### Clone the repository

```bash
git clone https://github.com/likesh25/real-time-log-monitor.git

cd real-time-log-monitor
```

### Backend setup

```bash
python3 -m venv venv

source venv/bin/activate

pip install -r requirements-dev.txt
```

Create the environment file:

```bash
cp .env.example .env
```

Start the FastAPI application:

```bash
uvicorn app.main:app --reload
```

Available endpoints:

- API: http://localhost:8000
- Swagger documentation: http://localhost:8000/docs
- Dashboard: http://localhost:8000/dashboard/

### Frontend development

Open another terminal:

```bash
cd frontend

npm ci

npm run dev
```

Development dashboard:

```text
http://localhost:5173
```

### Production frontend build

```bash
cd frontend

npm run build
```

The generated frontend is stored in `frontend/dist`.

FastAPI serves the production frontend when the backend is started with the production build available.

### Log generator

Normal traffic:

```bash
python -m app.log_generator.generator
```

Generate a finite batch:

```bash
python -m app.log_generator.generator --count 50 --interval 0.2
```

Simulate an incident:

```bash
python -m app.log_generator.generator --incident --count 100 --interval 0.2
```

Generate deterministic traffic:

```bash
python -m app.log_generator.generator --count 100 --seed 42
```

---

## 6. Docker Deployment

The project includes a multi-stage Dockerfile.

The first stage builds the React frontend using Node.js. The second stage installs Python dependencies, copies the backend and production frontend, and runs the application as a non-root user.

### Build the image

```bash
docker build -t real-time-log-monitor:v1 .
```

### Run with local Docker Compose

```bash
docker compose up --build -d
```

Check running services:

```bash
docker compose ps
```

View logs:

```bash
docker compose logs -f
```

Stop services:

```bash
docker compose down
```

The local configuration is separate from the AWS configuration. The original `compose.yaml` is retained for local development.

### AWS Docker Compose

The AWS-specific deployment configuration is:

```text
compose.aws.yaml
```

It defines:

- FastAPI application container.
- Log generator container.
- Nginx reverse proxy.
- Persistent SQLite volume.
- CloudWatch Logs logging driver.
- Application health checks.
- Container restart policies.

Validate the AWS Compose configuration:

```bash
docker compose -f compose.aws.yaml config -q
```

---

## 7. AWS Implementation

### 7.1 EC2 deployment

The application is hosted on an Ubuntu EC2 instance.

Instance configuration used during deployment:

- Instance type: t3.small.
- Operating system: Ubuntu 24.04.
- Architecture: x86_64.
- Region: ap-south-1.
- Container runtime: Docker.
- Orchestration: Docker Compose.

The EC2 instance runs the application, generator, and Nginx containers.

### 7.2 CloudWatch Logs

Docker uses the AWS CloudWatch Logs logging driver.

Log group:

```text
/real-time-log-monitor/ec2
```

Streams:

```text
app
generator
```

Application and generator logs are forwarded independently to CloudWatch Logs.

A metric filter monitors ERROR events.

Metric configuration:

```text
Namespace: RealTimeLogMonitor
Metric: ErrorCount
Value: 1
Filter pattern: ERROR
```

A CloudWatch alarm named `HighErrorRate-Alarm` monitors the resulting metric and sends notifications through SNS when its configured threshold is breached.

### 7.3 Lambda log processing

CloudWatch Logs subscription delivery invokes the Lambda function:

```text
aws/lambda/lambda_function.py
```

The Lambda function:

1. Decodes the CloudWatch Logs payload.
2. Decompresses the GZIP data.
3. Handles CloudWatch control messages.
4. Parses log messages.
5. Counts ERROR and CRITICAL events.
6. Archives the original batch in S3.
7. Applies DynamoDB-based alert cooldown.
8. Publishes structured notifications through SNS.

The Lambda function uses Python 3.12 and the AWS SDK (`boto3`).

### 7.4 S3 log archival

Processed CloudWatch Logs batches are archived in a private S3 bucket.

Object prefix:

```text
cloudwatch/batches/
```

Each batch receives a deterministic SHA-256-based object key.

This means retries of the same batch target the same S3 object key rather than creating a new object for every retry.

S3 provides durable storage for historical log analysis.

### 7.5 DynamoDB alert cooldown

The DynamoDB table:

```text
RealTimeLogMonitor-AlertCooldown
```

Uses:

```text
Partition key: alert_key
Type: String
```

The Lambda function uses conditional updates to manage alert reservations.

Cooldown configuration:

```text
Cooldown duration: 900 seconds
Reservation duration: 120 seconds
```

The reservation mechanism helps prevent concurrent Lambda executions from sending duplicate notifications for the same alert window.

DynamoDB TTL is enabled for cleanup. TTL deletion is asynchronous; the application also checks expiration values in its conditional expressions.

### 7.6 SNS notifications

SNS topic:

```text
RealTimeLogMonitor-Alerts
```

The Lambda function publishes structured JSON messages containing:

- Alert severity.
- Log group.
- Log stream.
- Total events.
- ERROR count.
- CRITICAL count.
- Processing timestamp.
- Cooldown duration.

An email subscription delivers notifications to the confirmed subscriber.

### 7.7 Athena historical analysis

Amazon Athena queries the archived JSON log batches directly from S3.

Database:

```sql
CREATE DATABASE IF NOT EXISTS real_time_log_monitor;
```

Example table:

```sql
CREATE EXTERNAL TABLE IF NOT EXISTS log_archive (
    processed_at string,
    log_group string,
    log_stream string,
    total_events int,
    log_events array<
        struct<
            id:string,
            timestamp:bigint,
            message:string
        >
    >
)
ROW FORMAT SERDE
'org.openx.data.jsonserde.JsonSerDe'
LOCATION
's3://YOUR_BUCKET_NAME/cloudwatch/'
TBLPROPERTIES (
    'has_encrypted_data'='false'
);
```

Replace `YOUR_BUCKET_NAME` with the actual S3 bucket name.

Example query to count ERROR and CRITICAL events:

```sql
SELECT
    COUNT(*) AS total_events
FROM log_archive
CROSS JOIN UNNEST(log_events) AS t(event)
WHERE
    UPPER(event.message) LIKE '%ERROR%'
    OR UPPER(event.message) LIKE '%CRITICAL%';
```

Historical analysis can be extended with service-level filtering, severity distribution, and time-based aggregation.

Athena scans data under the configured S3 location. Use targeted queries to control scanned data and query costs.

### 7.8 Slack notifications

FastAPI includes an optional Slack notifier.

Configure:

```env
SLACK_WEBHOOK_URL=
```

Set the incoming webhook URL in the deployment environment to enable notifications.

Slack messages include alert severity, type, service, metric value, threshold, and detection window.

The webhook URL must remain secret and must never be committed to Git.

### 7.9 Global alert notification toggle

The dashboard header includes a global **Alerts ON / OFF** switch.

Persistence:

- In AWS, the setting is stored as one item in the existing DynamoDB cooldown table (`RealTimeLogMonitor-AlertCooldown`). This avoids adding a new service and gives FastAPI and Lambda one shared source of truth.
- Without a configured DynamoDB table, the local application persists the setting to `data/alert_notifications.json`, which lives on the persistent Docker volume.
- If no explicit setting exists, the default is **ON**.

Setting item key:

```text
__config__#alert_notifications
```

The item deliberately has no `expires_at` attribute, so DynamoDB TTL cannot delete it.

What the toggle controls:

- **ON:** PulseLog application anomaly alerts are sent to Slack, and Lambda publishes SNS alert notifications.
- **OFF:** Notification delivery is suppressed. Log ingestion, anomaly detection, alert history, cooldown/deduplication, Lambda processing, S3 archival, Athena analytics and dashboard updates continue normally.
- The setting is enforced in the backend and Lambda, not only in React.

Scope and CloudWatch alarms:

- The toggle covers application-generated Slack alerts and Lambda-generated SNS alerts.
- The existing CloudWatch metric alarm (`HighErrorRate-Alarm`) publishes directly to SNS and therefore **bypasses** the application/Lambda setting. It is intentionally treated as an infrastructure safety alarm and remains active when PulseLog notifications are OFF.
- To include that alarm in the same toggle, route the alarm through Lambda or a dedicated operations SNS topic instead of subscribing email directly to it. Do not disable or delete the alarm as part of this toggle.

AWS configuration added to `compose.aws.yaml`:

```env
ALERT_NOTIFICATIONS_TABLE=RealTimeLogMonitor-AlertCooldown
ALERT_NOTIFICATIONS_REGION=ap-south-1
AWS_REGION=ap-south-1
```

The EC2 instance role needs read/write access to the settings item:

```json
{
  "Effect": "Allow",
  "Action": ["dynamodb:GetItem", "dynamodb:PutItem"],
  "Resource": "arn:aws:dynamodb:ap-south-1:ACCOUNT_ID:table/RealTimeLogMonitor-AlertCooldown"
}
```

The Lambda execution role already needs `dynamodb:GetItem` in addition to its existing cooldown `UpdateItem` permission.

### 7.10 Nginx authentication and HTTPS access

Nginx acts as a reverse proxy in front of FastAPI.

The deployed configuration uses HTTP Basic Authentication.

The password file is:

```text
.htpasswd
```

It is mounted read-only into the Nginx container and excluded from Git and Docker build context.

A Cloudflare Quick Tunnel was used to provide temporary HTTPS access to the dashboard without opening an inbound application port.

Quick Tunnel URLs are temporary and may change after restarting the tunnel.

**Security note:** Basic Authentication is applied through the Nginx proxy. Direct access to the FastAPI application is not independently authenticated. This deployment should not be treated as a fully hardened production security architecture.

---

## 8. API Documentation

Base URL:

```text
http://localhost:8000
```

Interactive API documentation:

```text
http://localhost:8000/docs
```

### Logs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/logs` | Ingest a log |
| GET | `/logs` | Query logs with filters and pagination |
| GET | `/logs/{log_id}` | Retrieve an individual log |

### Statistics

| Method | Endpoint | Description |
|---|---|---|
| GET | `/stats/overview` | Overall monitoring statistics |
| GET | `/stats/services` | Service-level statistics |
| GET | `/stats/timeseries` | Time-series monitoring data |

### Alerts

| Method | Endpoint | Description |
|---|---|---|
| GET | `/alerts` | Retrieve alert history |
| GET | `/alerts/stats` | Alert statistics |
| POST | `/alerts/{id}/acknowledge` | Acknowledge an alert |

### Configuration

| Method | Endpoint | Description |
|---|---|---|
| GET | `/config` | Retrieve detection configuration |
| PUT | `/config` | Update detection thresholds |

### Notifications

| Method | Endpoint | Description |
|---|---|---|
| GET | `/notifications` | Retrieve the global notification setting |
| PUT | `/notifications` | Turn Slack/SNS alert delivery ON or OFF |

### System and real-time endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Application information |
| GET | `/health` | Liveness check |
| GET | `/health/ready` | Readiness check |
| GET | `/system/info` | System information |
| WS | `/ws/live` | Real-time WebSocket events |

---

## 9. Testing and Validation

The following results were verified during development.

| Component | Verification | Result |
|---|---|---|
| Backend | pytest | 78 passed |
| Frontend | Vitest | 11 passed |
| Frontend build | Vite production build | Successful |
| Python source | py_compile | Successful |
| Docker Compose | Local configuration validation | Passed |
| AWS Compose | Configuration validation | Passed |
| CloudWatch Logs | EC2 log forwarding | Verified |
| CloudWatch Alarm | SNS notification | Verified |
| Lambda | CloudWatch Logs event processing | Verified |
| S3 | Log batch archival | Verified |
| DynamoDB | Alert cooldown table | Verified |
| SNS | Email notifications | Verified |
| Athena | Historical log queries | Verified |
| Slack | Application anomaly notifications | Verified |
| Notifications | Global ON/OFF, persistence and Lambda suppression | Verified |
| Dashboard clock | Asia/Kolkata (IST) formatting | Verified |
| Nginx | Basic Authentication | Verified |
| Cloudflare | HTTPS Quick Tunnel access | Verified |

### Backend tests

```bash
source venv/bin/activate

pytest -q
```

Previously verified result:

```text
78 passed
```

### Frontend tests

```bash
cd frontend

npm test
```

Previously verified result:

```text
2 test files passed
11 tests passed
```

### Production build

```bash
npm run build
```

The TypeScript build completed successfully. Vite reported a bundle-size warning for the main JavaScript chunk, which remains an optimization opportunity.

---

## 10. Reliability and Design Considerations

The system includes several mechanisms to improve processing reliability:

- FastAPI duplicate log ID handling.
- Persistent application-level alert history.
- Alert cooldown and deduplication.
- CloudWatch Logs batch delivery to Lambda.
- Deterministic S3 object keys for repeated batches.
- DynamoDB conditional updates for alert reservations.
- SNS notification error propagation.
- Container health checks and restart policies.

These mechanisms do not provide distributed exactly-once processing.

For example, if SNS publishing succeeds but the subsequent DynamoDB cooldown update fails, a retry can potentially publish the same notification again.

The implementation should therefore be understood as retry-aware and partially idempotent, rather than exactly-once.

---

## 11. Known Limitations

- SQLite is intended for this deployment scale and is not a distributed production database.
- The anomaly detector uses an in-memory sliding window.
- Multiple FastAPI workers can maintain separate detection states.
- Lambda processes CloudWatch Logs subscription batches, not Kinesis shards.
- No Kinesis checkpointing or shard-level processing is implemented.
- DynamoDB TTL deletion is asynchronous.
- S3 archival uses deterministic keys but does not guarantee exactly-once delivery across all services.
- SNS and Slack notifications are separate notification paths.
- The global alert toggle does not suppress direct CloudWatch alarm-to-SNS actions; those infrastructure safety alarms remain active by design.
- Nginx Basic Authentication protects the proxied dashboard, but direct FastAPI access has no independent authentication.
- Cloudflare Quick Tunnel URLs are temporary.
- Athena queries can scan increasing amounts of data as the archive grows.
- The frontend main JavaScript bundle can be optimized further.
- The current architecture is a learning and portfolio deployment, not a fully hardened enterprise observability platform.

---

## 12. Future Improvements

Potential improvements include:

- PostgreSQL migration and database schema migrations.
- Redis or a shared streaming mechanism for distributed anomaly detection.
- Improved event-level idempotency and notification delivery tracking.
- Alert escalation and grouping.
- Dashboard role-based authentication.
- Automated infrastructure provisioning using Terraform.
- CI/CD with GitHub Actions.
- Container image publishing to Amazon ECR.
- Automated S3 lifecycle policies and Athena partitioning.
- Frontend route-based code splitting.
- Expanded integration and failure-recovery tests.

---

## 13. Project Objective

PulseLog demonstrates an end-to-end observability workflow combining application development, containerization, cloud infrastructure, event processing, alerting, and historical log analytics.

It brings together:

- Backend API development.
- Real-time monitoring.
- Anomaly detection.
- Docker-based deployment.
- AWS infrastructure configuration.
- Serverless log processing.
- Cloud storage and analytics.
- Notification and alert management.
- Secure reverse-proxy access.

**Repository:** https://github.com/likesh25/real-time-log-monitor
