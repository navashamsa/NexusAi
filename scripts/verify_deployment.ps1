param(
    [string]$BaseUrl = "http://127.0.0.1:8000"
)

$ErrorActionPreference = "Stop"

function Assert-Equal([object]$Actual, [object]$Expected, [string]$Message) {
    if ($Actual -ne $Expected) {
        throw "$Message. Expected '$Expected', received '$Actual'."
    }
}

function Post-Json([string]$Uri, [hashtable]$Body) {
    return Invoke-RestMethod -Uri $Uri -Method Post -ContentType "application/json" -Body ($Body | ConvertTo-Json)
}

try {
    $health = Invoke-RestMethod "$BaseUrl/health"
    Assert-Equal $health.status "healthy" "Health check failed"

    $reset = Invoke-RestMethod "$BaseUrl/simulator/reset" -Method Post
    Assert-Equal $reset.message "Simulator reset successfully" "Simulator reset failed"

    $summary = Invoke-RestMethod "$BaseUrl/services/summary"
    Assert-Equal $summary.total_services 4 "Unexpected service count"
    Assert-Equal $summary.healthy 4 "Environment did not reset healthy"

    $injected = Post-Json "$BaseUrl/services/SVC-001/inject-failure" @{ failure_type = "service_unavailable" }
    Assert-Equal $injected.service.status "failed" "Failure injection failed"

    $scan = Invoke-RestMethod "$BaseUrl/agents/monitoring/scan" -Method Post
    Assert-Equal $scan.incidents.Count 1 "Monitoring did not create one incident"
    $incidentId = $scan.incidents[0].incident_id

    $knowledge = Invoke-RestMethod "$BaseUrl/incidents/$incidentId/knowledge"
    if ($knowledge.results.Count -lt 1) { throw "Knowledge retrieval returned no runbook context." }

    $paused = Post-Json "$BaseUrl/agents/orchestration/run" @{ incident_id = $incidentId }
    Assert-Equal $paused.incident_status "awaiting_approval" "Governance did not pause high-risk recovery"

    $decision = Post-Json "$BaseUrl/incidents/$incidentId/approval" @{ approved = $true; approver = "deployment-smoke-test" }
    Assert-Equal $decision.incident_status "investigating" "Approval did not return incident to investigation"

    $completed = Post-Json "$BaseUrl/agents/orchestration/run" @{ incident_id = $incidentId }
    Assert-Equal $completed.incident_status "resolved" "Incident did not resolve after validation"

    $audit = Invoke-RestMethod "$BaseUrl/incidents/$incidentId/audit"
    Assert-Equal $audit.total_events 6 "Unexpected lifecycle audit event count"

    Write-Output "DEPLOYMENT_SMOKE_TEST=PASS"
    Write-Output "INCIDENT_ID=$incidentId"
}
catch {
    Write-Error "DEPLOYMENT_SMOKE_TEST=FAIL: $($_.Exception.Message)"
    exit 1
}
