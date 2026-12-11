from backend.models.incident import Incident, IncidentStatus
from backend.models.recovery import RecoveryAction, RecoveryResult
from backend.governance.governance_service import governance_service
from backend.services.incident_registry import incident_registry
from backend.simulator.enterprise import enterprise_simulator


class RecoveryPreconditionError(RuntimeError):
    """Raised when an incident is not ready for recovery."""


class RecoveryActionError(ValueError):
    """Raised when a requested recovery action is not allowed."""


RECOVERY_ACTIONS_BY_ERROR_CODE = {
    "HTTP_503": RecoveryAction.RESTART_SERVICE,
    "HTTP_504": RecoveryAction.CONTROLLED_RETRY,
    "HTTP_401": RecoveryAction.REFRESH_TOKEN,
    "DB_CONNECTION_REFUSED": RecoveryAction.RECONNECT_DATABASE,
    "HIGH_LATENCY": RecoveryAction.RUN_LATENCY_DIAGNOSTICS,
    "UNKNOWN_ERROR": RecoveryAction.ESCALATE_HUMAN,
}

RECOVERY_ALLOWLIST = frozenset(RecoveryAction)


class RecoveryAgent:
    def __init__(self):
        self.agent_id = "AGENT-003"
        self.agent_name = "Recovery Agent"

    def get_recommended_action(self, incident: Incident):
        return RECOVERY_ACTIONS_BY_ERROR_CODE.get(
            incident.error_code,
            RecoveryAction.ESCALATE_HUMAN,
        )

    def recover(
        self,
        incident: Incident,
        action: RecoveryAction | None = None,
    ) -> RecoveryResult:
        if incident.status != IncidentStatus.INVESTIGATING:
            raise RecoveryPreconditionError(
                "Incident must be investigated before recovery."
            )

        recommended_action = self.get_recommended_action(incident)
        selected_action = action or recommended_action

        if governance_service.requires_approval(selected_action):
            approval = governance_service.get_approval_for_incident(
                incident.incident_id
            )
            if approval is None or approval.status.value != "approved":
                raise RecoveryPreconditionError(
                    "Human approval is required before this recovery action."
                )

        if selected_action not in RECOVERY_ALLOWLIST:
            raise RecoveryActionError(
                f"Recovery action {selected_action.value} is not allowlisted."
            )

        if selected_action != recommended_action:
            raise RecoveryActionError(
                "Requested recovery action does not match the investigation recommendation."
            )

        result = enterprise_simulator.execute_recovery(
            incident.service_id,
            selected_action,
        )

        if result is None:
            raise RecoveryActionError(
                f"Service {incident.service_id} was not found."
            )

        incident_status = (
            IncidentStatus.ESCALATED.value
            if selected_action == RecoveryAction.ESCALATE_HUMAN
            else (
                IncidentStatus.INVESTIGATING.value
                if selected_action == RecoveryAction.RUN_LATENCY_DIAGNOSTICS
                else IncidentStatus.RECOVERING.value
            )
        )

        recovery_result = RecoveryResult(
            incident_id=incident.incident_id,
            action=selected_action,
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            incident_status=incident_status,
            executed=result["executed"],
            message=result["message"],
            service_id=incident.service_id,
            service_status=result["service"].status.value,
            event_id=result["event"].event_id,
        )

        incident_registry.update_recovery(recovery_result)
        return recovery_result


recovery_agent = RecoveryAgent()
