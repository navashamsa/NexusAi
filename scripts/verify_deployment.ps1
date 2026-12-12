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

$currentStep = "startup"
function Write-Step([int]$Number, [string]$Description) {
    $script:currentStep = $Description
    Write-Host "[$Number/10] $Description" -ForegroundColor Cyan
}

try {
    Write-Step 1 "Checking API health"
    $health = Invoke-RestMethod "$BaseUrl/health"
    Assert-Equal $health.status "healthy" "Health check failed"
    Write-Host "      status=$($health.status)" -ForegroundColor DarkGray

    Write-Step 2 "Resetting simulator and incident state"
    $reset = Invoke-RestMethod "$BaseUrl/simulator/reset" -Method Post
    Assert-Equal $reset.message "Simulator reset successfully" "Simulator reset failed"
    Write-Host "      message=$($reset.message)" -ForegroundColor DarkGray

    Write-Step 3 "Verifying healthy baseline"
    $summary = Invoke-RestMethod "$BaseUrl/services/summary"
    Assert-Equal $summary.total_services 4 "Unexpected service count"
    Assert-Equal $summary.healthy 4 "Environment did not reset healthy"
    Write-Host "      services=$($summary.total_services), healthy=$($summary.healthy)" -ForegroundColor DarkGray

    Write-Step 4 "Injecting service_unavailable into SVC-001"
    $injected = Post-Json "$BaseUrl/services/SVC-001/inject-failure" @{ failure_type = "service_unavailable" }
    Assert-Equal $injected.service.status "failed" "Failure injection failed"
    Write-Host "      service=$($injected.service.service_id), status=$($injected.service.status), error=$($injected.service.last_error)" -ForegroundColor DarkGray

    Write-Step 5 "Running Monitoring Agent scan"
    $scan = Invoke-RestMethod "$BaseUrl/agents/monitoring/scan" -Method Post
    Assert-Equal $scan.incidents.Count 1 "Monitoring did not create one incident"
    $incidentId = $scan.incidents[0].incident_id
    Write-Host "      incidents_created=$($scan.incidents.Count), incident_id=$incidentId" -ForegroundColor DarkGray

    Write-Step 6 "Retrieving grounded knowledge context"
    $knowledge = Invoke-RestMethod "$BaseUrl/incidents/$incidentId/knowledge"
    if ($knowledge.results.Count -lt 1) { throw "Knowledge retrieval returned no runbook context." }
    Write-Host "      knowledge_results=$($knowledge.results.Count)" -ForegroundColor DarkGray

    Write-Step 7 "Running orchestration until approval is required"
    $paused = Post-Json "$BaseUrl/agents/orchestration/run" @{ incident_id = $incidentId }
    Assert-Equal $paused.incident_status "awaiting_approval" "Governance did not pause high-risk recovery"
    Write-Host "      incident_status=$($paused.incident_status), action=$($paused.recovery.recommended_action)" -ForegroundColor DarkGray

    Write-Step 8 "Submitting human approval"
    $decision = Post-Json "$BaseUrl/incidents/$incidentId/approval" @{ approved = $true; approver = "deployment-smoke-test" }
    Assert-Equal $decision.incident_status "investigating" "Approval did not return incident to investigation"
    Write-Host "      approved=$($decision.approved), incident_status=$($decision.incident_status)" -ForegroundColor DarkGray

    Write-Step 9 "Resuming orchestration for recovery and validation"
    $completed = Post-Json "$BaseUrl/agents/orchestration/run" @{ incident_id = $incidentId }
    Assert-Equal $completed.incident_status "resolved" "Incident did not resolve after validation"
    Write-Host "      incident_status=$($completed.incident_status)" -ForegroundColor DarkGray

    Write-Step 10 "Verifying lifecycle audit trail"
    $audit = Invoke-RestMethod "$BaseUrl/incidents/$incidentId/audit"
    Assert-Equal $audit.total_events 6 "Unexpected lifecycle audit event count"
    Write-Host "      audit_events=$($audit.total_events), incident_id=$incidentId" -ForegroundColor DarkGray

    Write-Host ""
    Write-Output "DEPLOYMENT_SMOKE_TEST=PASS"
    Write-Output "INCIDENT_ID=$incidentId"
}
catch {
    Write-Error "DEPLOYMENT_SMOKE_TEST=FAIL at '$currentStep': $($_.Exception.Message)"
    exit 1
}
