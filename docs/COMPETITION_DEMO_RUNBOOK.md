# NEXUS AI Competition Demonstration Runbook

This runbook demonstrates one complete governed incident lifecycle in
approximately five minutes. It uses deterministic demo mode, so no paid AI
credentials or network access are required.

The demo uses `NEXUS_CONNECTOR_MODE=demo`, which keeps monitoring connected to
the deterministic local simulator. Live HTTP connectors are a separate
production configuration and are not required for the competition flow.
The runbook also keeps `NEXUS_KNOWLEDGE_MODE=lexical` for deterministic
retrieval; TF-IDF vector retrieval is an optional production experiment.

## 1. Start the platform

From the repository root, open two PowerShell terminals.

Terminal 1:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.main:app --reload
```

Terminal 2:

```powershell
cd frontend
npm run dev
```

Open <http://localhost:5173>. The dashboard should show four services, a
visible `DEMO MODE` label, and an enabled `Auto-refresh` control.

## 2. Run the automated acceptance flow

With the backend running, execute:

```powershell
.\scripts\verify_deployment.ps1
```

A successful run prints each of the ten lifecycle steps, a safe response
summary, then ends with `DEPLOYMENT_SMOKE_TEST=PASS` and a resolved incident.
If a step fails, the final error identifies the step name; credentials and
full response payloads are never printed. This is the fastest repeatable
demonstration path.

For the visual walkthrough, click `Simulate failure` beside a healthy service.
Select the incident that appears, then click `Start guided investigation`.
The journey advances through failure detection, investigation and runbook
evidence until the visible `Approval required` gate appears. Use `Approve` to
continue the safe demo or `Reject` to demonstrate escalation. After approval,
click `Run recovery and validation`; the service returns healthy, the incident
becomes resolved, and the audit timeline shows each transition. The frontend
polls automatically every few seconds and can be paused with `Auto-refresh`.

## 3. Explain the lifecycle to judges

1. The enterprise simulator injects an `HTTP_503` service failure.
2. Monitoring detects the failed service and creates an incident.
3. Investigation maps the evidence to a probable root cause and retrieves a
   matching operational runbook from the knowledge base.
4. Governance pauses the workflow because `restart_service` is high risk.
5. A human operator approves the action explicitly.
6. Recovery executes the allowlisted restart.
7. Validation confirms service health and resolves the incident.
8. The audit endpoint shows each lifecycle transition.

The important safety boundary is that orchestration cannot silently perform a
high-risk restart. Approval is a required state transition.

## 4. Manual API fallback

If the frontend is unavailable, use the Swagger UI at
<http://127.0.0.1:8000/docs> or PowerShell:

```powershell
$base = "http://127.0.0.1:8000"
Invoke-RestMethod "$base/simulator/reset" -Method Post
Invoke-RestMethod "$base/services/SVC-001/inject-failure" -Method Post `
  -ContentType "application/json" -Body '{"failure_type":"service_unavailable"}'
$scan = Invoke-RestMethod "$base/agents/monitoring/scan" -Method Post
$incidentId = $scan.incidents[0].incident_id
Invoke-RestMethod "$base/incidents/$incidentId/knowledge"
$paused = Invoke-RestMethod "$base/agents/orchestration/run" -Method Post
Invoke-RestMethod "$base/incidents/$incidentId/approval" -Method Post `
  -ContentType "application/json" -Body '{"approved":true,"approver":"demo-operator"}'
Invoke-RestMethod "$base/agents/orchestration/run" -Method Post `
  -ContentType "application/json" -Body (ConvertTo-Json @{ incident_id = $incidentId })
Invoke-RestMethod "$base/incidents/$incidentId/audit"
```

## 5. Alternate safety demonstrations

- Inject `high_latency`: diagnostics execute, but the incident remains
  `investigating` and is not falsely marked recovered.
- Inject `unknown_error`: the workflow escalates rather than guessing a
  recovery action.
- Reject the approval: the incident becomes `escalated` and recovery does
  not execute.
