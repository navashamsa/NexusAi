# NEXUS AI Deployment Checklist

## Before the demonstration

- [ ] Windows machine has Python 3.12 and Node.js installed.
- [ ] Repository is on the intended `main` commit.
- [ ] `.venv` exists and `python -m pytest -v` passes.
- [ ] `frontend\node_modules` is installed and `npm run build` passes.
- [ ] `.env` is not committed; use `.env.example` as the configuration template.
- [ ] Keep `NEXUS_EXECUTION_MODE=demo` for the no-credential demonstration.
- [ ] Set `NEXUS_ENVIRONMENT` and `NEXUS_LOG_LEVEL` explicitly for the target environment.
- [ ] For protected deployments, enable authentication and configure distinct
  operator and approver keys through a secure secret store.
- [ ] Keep `NEXUS_CONNECTOR_MODE=demo` for the competition runbook, or validate
  every HTTP health endpoint and its manifest before enabling live monitoring.
- [ ] Store connector credentials in the deployment secret store and reference
  only their variable names from `NEXUS_CONNECTOR_MANIFEST`.
- [ ] Keep `NEXUS_KNOWLEDGE_MODE=lexical` for the competition demo; validate
  TF-IDF retrieval quality against approved runbooks before production use.
- [ ] Confirm ports 8000 and 5173 are available.
- [ ] Run `scripts\verify_deployment.ps1` once before presenting.

## Launch commands

Backend:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Frontend:

```powershell
cd frontend
npm run dev -- --host 127.0.0.1
```

## Safety checks

- [ ] Demo mode is visibly labelled in the command center.
- [ ] Command center auto-refresh is enabled for the guided incident demo.
- [ ] `Simulate failure` is used only against the local simulator, never a
  real enterprise service.
- [ ] Guided incident view shows investigation evidence, approval controls,
  recovery/validation state and the audit timeline.
- [ ] High-risk restart/database reconnect actions pause for approval.
- [ ] Unknown failures escalate without automated recovery.
- [ ] Diagnostic-only latency handling does not claim recovery.
- [ ] Audit records are visible through `GET /incidents/{id}/audit`.
- [ ] `GET /health` returns liveness and `GET /ready` returns readiness.
- [ ] Scrape `GET /metrics` from the approved monitoring system and configure
  alerts for elevated failures and latency.
- [ ] Forward and retain `X-Trace-ID` and `X-Request-ID` in the approved log
  and tracing system.
- [ ] Configure `NEXUS_ALERT_WEBHOOK_URL` only after validating the endpoint,
  timeout, payload handling, and failure behavior.
- [ ] For a single-process deployment, enable and tune the built-in mutation
  rate limiter; use a shared gateway limit when running multiple instances.
- [ ] No API key, token, or private endpoint is shown on screen.
- [ ] Operator actions use `X-API-Key` with the operator credential.
- [ ] Approval decisions use `X-API-Key` with the separate approver credential.

## Recovery plan

- Reset the simulator with `POST /simulator/reset` or restart the backend.
- If the frontend is unavailable, use Swagger at `/docs`.
- If an incident remains active, run the smoke test again; each test begins
  with a simulator and registry reset.
- If the API is unavailable, verify the backend terminal and port 8000 before
  restarting the frontend.

## Known limitation

The enterprise environment is a deterministic simulator, not a live
production integration. The demonstrated business value is an MVP target;
production connectors, vector-backed RAG, and LangGraph remain future work.
