# NEXUS AI

NEXUS AI is an Autonomous Enterprise Operations Platform that detects
simulated enterprise failures, investigates probable causes, requests human
approval for high-risk recovery, executes governed actions, validates the
result, and preserves an audit trail.

## Quick start on Windows

Use PowerShell from the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the command center at <http://localhost:5173> or the API documentation
at <http://127.0.0.1:8000/docs>.

The liveness endpoint is `GET /health`; the readiness endpoint is
`GET /ready`. Readiness validates runtime configuration and the SQLite
connection and returns HTTP 503 when either check fails.
The Prometheus-compatible `GET /metrics` endpoint exposes request counts and
duration sums for operational monitoring.
Requests also propagate `X-Trace-ID` and `X-Request-ID` response headers for
cross-service troubleshooting.
Incident creation can optionally notify a generic webhook through
`NEXUS_ALERT_WEBHOOK_URL`. Delivery failures are non-blocking and do not alter
incident processing.

Production deployments can enable the dependency-free mutation rate limiter
with `NEXUS_RATE_LIMIT_ENABLED=true`. It applies a per-client sliding window
to simulator reset and monitoring scan operations, returning HTTP 429 with a
`Retry-After` header when the configured request count is exceeded. It is
disabled by default for the competition demo; deploy a shared gateway limit
when multiple application instances are used.

The default execution mode is deterministic demo mode and does not require an
AI API key. Configuration is documented in [.env.example](.env.example).

For a protected deployment, set `NEXUS_AUTH_ENABLED=true`, provide distinct
`NEXUS_OPERATOR_API_KEY` and `NEXUS_APPROVER_API_KEY` values through a secure
environment or secret store, and send the selected key in the `X-API-Key`
header. Operator credentials can run lifecycle operations; approver
credentials can decide high-risk recovery approvals. Keep authentication
disabled only for the local demo.

## Enterprise connectors

Monitoring uses a provider-neutral, read-only connector boundary.
`NEXUS_CONNECTOR_MODE=demo` keeps the deterministic simulator used by the
competition runbook. Set `NEXUS_CONNECTOR_MODE=http` and provide
`NEXUS_CONNECTOR_MANIFEST` as JSON to poll external health endpoints. Each
manifest entry supplies `url` and `name`, with optional `description` and
`service_type`; the endpoint response must include `status` and may include
response-time and error fields. Connector failures are reported as unavailable
and do not trigger recovery actions.

HTTP connector credentials are referenced by manifest variable names such as
`api_key_env` and are resolved through the secret-provider boundary. The demo
does not require connector credentials; production deployments should replace
the environment provider with their approved vault adapter.

Knowledge retrieval is also configurable. `NEXUS_KNOWLEDGE_MODE=lexical` is
the deterministic competition default. `NEXUS_KNOWLEDGE_MODE=tfidf` enables a
dependency-free vector retrieval baseline using the same runbook documents
and response contract; a managed embedding/vector store can replace this
implementation later without changing the agents.

## Verification

Run the complete backend regression suite:

```powershell
python -m pytest -v
```

Run the deployment smoke test while the backend is running:

```powershell
.\scripts\verify_deployment.ps1
```

The smoke test exercises reset, health, service inventory, failure injection,
monitoring, investigation, knowledge retrieval, approval, recovery,
validation, resolution, and audit retrieval.

The command center also provides a guided visual demo. Select `Simulate
failure` on a healthy service, open the created incident, and use the guided
journey to run investigation, review runbook evidence, approve or reject the
high-risk action, continue recovery and validation, and review the audit
timeline. Auto-refresh is enabled by default so service and incident state
updates without repeated manual refreshes.

## Competition demonstration

Follow [COMPETITION_DEMO_RUNBOOK.md](docs/COMPETITION_DEMO_RUNBOOK.md) for the
judge-ready five-minute scenario and [DEPLOYMENT_CHECKLIST.md](docs/DEPLOYMENT_CHECKLIST.md)
for pre-demo preparation and recovery steps.

## Architecture constraints

- Standalone Windows execution; Docker and UiPath are not required.
- Demo mode is deterministic and safe to run without paid services.
- Recovery actions are allowlisted and high-risk actions require approval.
- SQLite stores incident snapshots, approvals, and lifecycle audit events.
- The React frontend is a command center over the existing FastAPI API; it
  does not bypass governance or execute recovery directly.
