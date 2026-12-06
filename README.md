# PulseLog — Real-Time Log Monitoring & Anomaly Alerting

A complete, local cloud-observability project: a FastAPI ingestion and detection
backend with persistent SQLite storage, plus a professional React dashboard that
updates in real time.

> **Deployment boundary:** this repository intentionally stops before Docker and
> AWS work. Section 9 documents the planned deployment path; no Dockerfile,
> Compose file, container, or AWS resource is included.

---

## 1. Project structure

```
real-time-log-monitor/
├── app/
│   ├── main.py                  # FastAPI app factory, middleware, exception handlers
│   ├── config.py                # pydantic-settings (env / .env)
│   ├── database.py              # SQLAlchemy engine, sessions, SQLite pragmas
│   ├── models.py                # LogRecord, Alert, DetectionConfigRow
│   ├── schemas.py               # Pydantic request/response contracts
│   ├── repository.py            # Queries, statistics aggregation, config persistence
│   ├── realtime.py              # Thread-safe WebSocket broadcaster
│   ├── logging_config.py        # Structured JSON logging + request IDs
│   ├── time_utils.py            # UTC storage/display helpers
│   ├── api/
│   │   ├── deps.py              # Shared FastAPI dependencies
│   │   ├── logs.py              # Ingestion + query endpoints
│   │   ├── stats.py             # Overview/services/timeseries/anomalies
│   │   ├── alerts.py            # Alert history + acknowledgement
│   │   ├── configuration.py     # GET/PUT detection thresholds
│   │   ├── system.py            # Health, readiness, system info
│   │   └── websocket.py         # /ws/live
│   ├── processor/
│   │   ├── detector.py          # Sliding-window anomaly detector
│   │   └── alert_service.py     # Cooldown-aware persisted alerts
│   └── log_generator/
│       └── generator.py         # Simulated log producer (normal/incident)
├── frontend/
│   ├── src/
│   │   ├── api/                 # Typed API client + TanStack Query hooks
│   │   ├── components/          # Layout, charts, shared UI
│   │   ├── hooks/               # WebSocket live-event hook
│   │   ├── lib/                 # Formatting helpers
│   │   ├── pages/               # Overview, Logs, Services, ServiceDetail,
│   │   │                        # Anomalies, Alerts, System
│   │   ├── test/                # Vitest setup
│   │   ├── App.tsx              # Routes
│   │   └── main.tsx             # Query client + HashRouter
│   ├── package.json
│   └── vite.config.ts
├── tests/                       # 67 backend tests
├── requirements.txt
├── requirements-dev.txt
├── .env.example
└── README.md
```

Generated or local-only directories (git-ignored): `venv/`, `data/`,
`frontend/node_modules/`, `frontend/dist/`, `.tools/`.

---

## 2. Architecture

```
                    ┌─────────────────────────────┐
                    │  Log generator (CLI)         │
                    │  normal / incident modes     │
                    └──────────────┬──────────────┘
                                   │ HTTP POST /logs
                                   ▼
┌──────────────────────────────────────────────────────────────┐
│                     FastAPI application                      │
│                                                              │
│  Request middleware ── structured logs + request IDs         │
│                                                              │
│  POST /logs ──► validation ──► SQLite (LogRecord)            │
│                     │                │                       │
│                     │                └── duplicate log_id →  │
│                     │                    200 {duplicate:true}│
│                     ▼                                        │
│             AnomalyDetector (sliding window)                 │
│               • error rate                                   │
│               • critical rate                                │
│               • p95 latency                                  │
│               • global + per-service scopes                  │
│                     │                                        │
│                     ▼                                        │
│             AlertService (cooldown + de-dup) ──► SQLite      │
│                     │                           (Alert)      │
│                     ▼                                        │
│             WebSocket broadcaster ──► /ws/live               │
│                                                              │
│  Read APIs: /logs /stats/* /alerts /anomalies /config        │
│             /health /health/ready /system/info               │
│                                                              │
│  Static mount: /dashboard → frontend/dist                    │
└──────────────────────────────┬───────────────────────────────┘
                               │ REST (polling) + WebSocket
                               ▼
┌──────────────────────────────────────────────────────────────┐
│                  React dashboard (PulseLog)                  │
│  Overview · Live logs · Services · Service detail            │
│  Anomalies · Alerts · System                                 │
│  TanStack Query (3–5s polling) + WebSocket invalidation      │
└──────────────────────────────────────────────────────────────┘
```

**Detection flow.** Each accepted log is added to an in-memory time-based
sliding window. Global and per-service scopes are evaluated after every insert.
A rule only fires once the window has `min_samples` events. Firing rules create
candidates; `AlertService` suppresses any candidate whose
`(alert_type, scope, service)` key already has an alert inside the cooldown
window, then persists the rest.

---

## 3. Implemented features

### Backend
- Validated log ingestion with idempotent duplicate handling.
- Sliding-window detection of high error rate, high critical rate, and p95
  latency spikes.
- Global and per-service anomaly attribution.
- Persisted alert history with cooldown-based de-duplication (survives restarts).
- Acknowledgement workflow and alert statistics.
- Persistent SQLite storage for logs, alerts, and detection configuration.
- Configurable thresholds via `GET/PUT /config`, applied immediately and
  persisted.
- Dashboard APIs: overview, service health, timeseries (optionally per service),
  anomaly rule state, alert lists/filters.
- Structured JSON logging, request IDs, request timing, global exception
  handlers, `503` database handling.
- Real-time WebSocket feed with a polling fallback in the dashboard.
- Detector reseeding from persisted logs on startup.

### Frontend
- Overview: totals, severity mix, error/critical rates, response-time trend,
  service health, recent alerts, live log tail.
- Live logs with search, service/level filters, pagination, auto-refresh toggle.
- Service list with health, error rate, p95 latency and last-seen.
- Service detail with per-service charts, rule state, recent logs and alerts.
- Anomaly page: global/per-service rule state, progress vs thresholds, editable
  threshold configuration.
- Alert history with severity/type/service/acknowledgement filters,
  pagination and acknowledge actions.
- System page: readiness, uptime, database, WebSocket clients, active config.
- Responsive dark UI, mobile navigation, loading/empty/error states, and live
  connection indicator.
- No fabricated statistics: every value comes from a real API response.

---

## 4. Technology stack

| Layer | Choice | Why |
| ----- | ------ | --- |
| API | FastAPI + Uvicorn | Typed contracts, automatic OpenAPI, async WebSockets |
| Validation | Pydantic 2 + pydantic-settings | Schema validation and env-driven config |
| Persistence | SQLAlchemy 2.1 + SQLite | Zero-ops local store; portable to Postgres/RDS |
| Detection | Pure Python sliding window | Framework-independent, deterministic, unit-testable |
| Logging | stdlib + custom JSON formatter | Structured logs with request IDs |
| Frontend | React 19 + TypeScript + Vite | Typed, fast HMR, production build |
| Styling | Tailwind CSS 4 | Consistent responsive design system |
| Data fetching | TanStack Query | Caching, polling, invalidation after WS events |
| Charts | Recharts | Composable severity and latency charts |
| Routing | React Router (HashRouter) | Works when served from a static subpath |
| Backend tests | pytest + FastAPI TestClient | 67 API/unit/integration tests |
| Frontend tests | Vitest + Testing Library | Component and formatting tests |

### Local Node toolchain note
On this Windows/WSL setup, Windows `node.exe` cannot execute package scripts over
a WSL UNC path. A project-local Linux Node (`v22.20.0`) is therefore installed in
`.tools/node` (git-ignored). Use `export PATH="$PWD/.tools/node/bin:$PATH"`
before frontend commands. This is a local workaround, not part of the app.

---

## 5. Local setup and execution

All commands run from the project root inside WSL.

### Backend

```bash
# Dependencies (the venv already exists in this workspace)
venv/bin/pip install -r requirements-dev.txt

# Optional configuration
cp .env.example .env

# Start the API with reload
venv/bin/uvicorn app.main:app --reload
```

- API: <http://localhost:8000>
- Swagger UI: <http://localhost:8000/docs>
- Dashboard: <http://localhost:8000/dashboard/> (after a frontend build)

Default database: `sqlite:///./data/logs.db` (created automatically).

### Frontend (development)

```bash
export PATH="$PWD/.tools/node/bin:$PATH"
cd frontend
npm install --legacy-peer-deps   # first time only
npm run dev                      # http://localhost:5173
```

Vite proxies `/logs`, `/alerts`, `/stats`, `/anomalies`, `/config`, `/health`,
`/system` and `/ws` to `http://localhost:8000`.

### Frontend production build

```bash
export PATH="$PWD/.tools/node/bin:$PATH"
cd frontend
npm run build
```

The build lands in `frontend/dist`; FastAPI serves it at `/dashboard` on the next
backend start/refresh.

### Generator

```bash
# Normal traffic, forever, 1/s
venv/bin/python -m app.log_generator.generator

# Finite normal run
venv/bin/python -m app.log_generator.generator --count 50 --interval 0.2

# Incident simulation (ERROR/CRITICAL heavy)
venv/bin/python -m app.log_generator.generator --incident --interval 0.1

# Deterministic run
venv/bin/python -m app.log_generator.generator --count 100 --seed 42
```

### Tests

```bash
venv/bin/python -m pytest -q

export PATH="$PWD/.tools/node/bin:$PATH"
cd frontend && npm test && npm run build
```

---

## 6. API documentation

Base URL: `http://localhost:8000`. Interactive docs at `/docs`.

### Logs

| Method | Path | Description |
| ------ | ---- | ----------- |
| POST | `/logs` | Ingest one log. `201` created, `200` with `duplicate:true` for a repeated `log_id`, `422` invalid. |
| GET | `/logs` | Paginated query. Filters: `limit` (1–500), `offset`, `service`, `level`, `search`, `since`, `until`. |
| GET | `/logs/{log_id}` | One log or `404`. |

`POST /logs` body:

```json
{
  "log_id": "uuid",
  "timestamp": "2026-12-06T12:00:00Z",
  "service": "auth-service",
  "level": "INFO",
  "message": "Request processed",
  "status_code": 200,
  "response_time_ms": 42
}
```

`level` is one of `INFO`, `WARNING`, `ERROR`, `CRITICAL`; `status_code` is
100–599; `response_time_ms` is ≥ 0.

### Statistics

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/stats/overview?window_seconds=300` | Totals, levels, rates, latency, service count, all-time total, active alerts. |
| GET | `/stats/services?window_seconds=300` | Per-service totals, rates, latency, last seen, health. |
| GET | `/stats/timeseries?window_seconds=900&bucket_seconds=30&service=` | Aligned buckets of volume/severity/latency, optionally filtered by service. |
| GET | `/anomalies/stats` | Current global and per-service rule state plus active config. |

### Alerts

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/alerts` | Paginated history. Filters: `limit`, `offset`, `service`, `alert_type`, `severity`, `acknowledged`, `since`. |
| GET | `/alerts/stats` | Totals, unacknowledged, last 24h, by severity/type, last alert time. |
| POST | `/alerts/{id}/acknowledge` | Mark acknowledged; `404` if missing. |

### Configuration

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/config` | Current persisted detection thresholds. |
| PUT | `/config` | Partial update; at least one field required; validated. |

Editable fields: `window_seconds` (10–3600), `min_samples` (5–10000),
`error_rate_threshold` (0–1), `critical_rate_threshold` (0–1),
`latency_p95_threshold_ms` (> 0), `cooldown_seconds` (1–86400).

### System / real time

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/` | Service banner. |
| GET | `/health` | Liveness (backward-compatible). |
| GET | `/health/ready` | Database + detector readiness, uptime, version. |
| GET | `/system/info` | Version, environment, uptime, DB, config, WS clients, log format. |
| WS | `/ws/live` | Events: `connected`, `log`, `alert`, `alert_acknowledged`, `config_updated`, `pong`. Send `ping` to keep alive. |

WebSocket event shape:

```json
{ "type": "log", "data": { "log_id": "…", "level": "ERROR", "…": "…" } }
```

---

## 7. Test results

Last verified locally:

| Suite | Command | Result |
| ----- | ------- | ------ |
| Backend | `venv/bin/python -m pytest -q` | **67 passed**, 1 harmless Starlette/httpx deprecation warning, ~3.4s |
| Frontend | `npm test` | **9 passed** (2 files) |
| Production build | `npm run build` | TypeScript clean; Vite built `dist/` (≈841 kB JS / 248 kB gzip) |
| Integration | scripted against a live server | `SEED_OK`, generator normal `32→42`, incident total `57`, `VERIFY_OK` |

Backend coverage includes:

- Ingestion, duplicate idempotency, validation, filtering, pagination, search.
- Sliding-window rules, minimum-sample gating, per-service attribution, pruning,
  seeding, live config updates.
- Alert cooldown expiry using persisted history, filters, acknowledgement.
- Statistics, timeseries alignment, per-service timeseries filtering, anomaly
  rule state.
- Config validation and persistence.
- Restart persistence of logs, alerts and config with detector reseeding.
- Performance (300 sequential posts under budget), concurrency (40 parallel
  posts, all unique), and WebSocket log/ping flows.

Integration verification also confirmed:
- `/dashboard/` serves the production build.
- Controlled incident traffic raises alerts.
- Repeated failures inside cooldown do not create duplicate alerts.
- Logs, alerts and configuration survive a full server restart.
- Normal and incident generator modes both ingest successfully.

---

## 8. Known limitations

- SQLite and the detector window are single-process; multi-worker Uvicorn would
  duplicate detection state. Use one worker locally (or a shared broker/stream
  in production).
- The detector window is in memory and reseeded only at startup for the current
  window; very high volumes beyond `max_samples` (5,000) are truncated.
- Cooldown de-duplication is per `(type, scope, service)` and does not implement
  alert grouping, escalation, or notifications (email/Slack).
- No authentication/authorization; suitable for local development only.
- Pagination is offset-based; deep pages can be slow at very large scale.
- No data-retention job; the SQLite database grows until manually pruned.
- Frontend is a single chunk (>500 kB); route-level code splitting is a future
  optimisation.
- The local `.tools/node` workaround is specific to this Windows/WSL workspace.
- SQLite is not a production multi-node store; see the deployment notes.

---

## 9. Docker & AWS deployment handoff (not implemented)

These are instructions for the next phase, **not** files that exist in this
repository. Nothing here has been created or deployed.

### 9.1 Containerisation plan

1. **Backend image**
   - Base: `python:3.12-slim` (or 3.14 to match local).
   - Copy `requirements.txt`, `pip install --no-cache-dir -r requirements.txt`.
   - Copy `app/` and the pre-built `frontend/dist/`.
   - Run as a non-root user; expose `8000`.
   - Command: `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1`
     (single worker preserves in-process detection state).
   - Env: `DATABASE_URL`, `LOG_FORMAT=json`, `ENVIRONMENT`, CORS origins,
     detection defaults.
   - Healthcheck: `GET /health/ready`.
2. **Frontend** is served by the backend at `/dashboard`; no separate web
   container is required for the local-equivalent deployment. Alternatively host
   `frontend/dist` on S3 + CloudFront and set `VITE_API_BASE_URL`.
3. **Compose** for local parity: one `api` service, a named volume for SQLite
   (`/app/data`), port `8000:8000`. Add a Postgres service when moving off SQLite.
4. **Persistence**: replace `DATABASE_URL` with Postgres (e.g.
   `postgresql+psycopg://…`) and run `Database.create_all()` on startup or add
   Alembic migrations before relying on RDS.

### 9.2 AWS target architecture

```
Producers ─► API Gateway / ALB ─► ECS Fargate (FastAPI)
                                   │  writes logs
                                   ▼
                          Kinesis Data Stream
                                   │
                 ┌─────────────────┴──────────────────┐
                 ▼                                    ▼
        Lambda (detection)                    Firehose → S3 (raw logs)
                 │                                    │
                 ▼                                    ▼
        DynamoDB / RDS (alerts)              Athena queries / archive
                 │
                 ▼
        SNS (notifications) ─► email/Slack/webhook
```

Mapping from this codebase:

- `POST /logs` → ALB/API Gateway → ECS service.
- `AnomalyDetector` → reusable Lambda handler; consume Kinesis records and keep
  window state in DynamoDB or use a Kinesis windowed analytics solution.
- `Alert` table → DynamoDB or RDS Postgres.
- `AlertService` cooldown → conditional writes / TTL in DynamoDB.
- WebSocket `/ws/live` → API Gateway WebSocket API or AppSync for scale-out.
- Dashboard → S3 + CloudFront, API base via `VITE_API_BASE_URL`.
- Logs → CloudWatch Logs in JSON; metrics/alarms from structured fields.

### 9.3 Suggested deployment sequence (for your own execution)

1. Build and run the backend image locally; confirm `/health/ready` and
   `/dashboard/`.
2. Push to ECR; create an ECS Fargate service behind an ALB with a target group
   health check on `/health/ready`.
3. Provision RDS Postgres; set `DATABASE_URL` via Secrets Manager; run migrations.
4. Add CloudWatch log group, alarms, and IAM task roles (least privilege).
5. Add the Kinesis/Lambda detection path if you want decoupled stream processing.
6. Host the dashboard on S3 + CloudFront, or keep it served by ECS.
7. Add SNS notifications and an API Gateway WebSocket layer as scale requires.

No AWS credentials, CLI configuration, resources, or paid services have been
used in this project.
