from datetime import datetime, timezone

from backend.models.governance import (
    ApprovalDecisionRequest,
    ApprovalRecord,
    ApprovalStatus,
    GovernanceResult,
)
from backend.models.incident import Incident, IncidentStatus
from backend.models.recovery import RecoveryAction
from backend.services.incident_registry import incident_registry
from backend.database.sqlite_store import database_store


HIGH_RISK_ACTIONS = frozenset({
    RecoveryAction.RESTART_SERVICE,
    RecoveryAction.RECONNECT_DATABASE,
})


class GovernancePreconditionError(RuntimeError):
    """Raised when an approval operation is not valid for the incident."""


class GovernanceService:
    def __init__(self):
        self.agent_id = "AGENT-006"
        self.agent_name = "Governance Agent"
        self._approvals: dict[str, ApprovalRecord] = {}
        for payload in database_store.load_approvals():
            approval = ApprovalRecord.model_validate(payload)
            self._approvals[approval.approval_id] = approval

    @staticmethod
    def requires_approval(action: RecoveryAction) -> bool:
        return action in HIGH_RISK_ACTIONS

    def get_approval_for_incident(self, incident_id: str):
        for approval in reversed(list(self._approvals.values())):
            if approval.incident_id == incident_id:
                return approval.model_copy(deep=True)
        return None

    def request_approval(
        self,
        incident: Incident,
        action: RecoveryAction,
    ) -> GovernanceResult:
        if incident.status not in (
            IncidentStatus.INVESTIGATING,
            IncidentStatus.AWAITING_APPROVAL,
        ):
            raise GovernancePreconditionError(
                "Incident must be investigating before approval can be requested."
            )

        if not self.requires_approval(action):
            raise GovernancePreconditionError(
                f"Recovery action {action.value} does not require approval."
            )

        existing = self.get_approval_for_incident(incident.incident_id)
        if existing is not None and existing.status == ApprovalStatus.PENDING:
            approval = existing
        else:
            approval = ApprovalRecord(
                incident_id=incident.incident_id,
                action=action,
            )
            self._approvals[approval.approval_id] = approval
            database_store.save_approval(approval)

        incident_registry.update_approval_request(approval)
        return self._result(
            approval,
            IncidentStatus.AWAITING_APPROVAL.value,
            "Human approval is required before this recovery action can execute.",
        )

    def decide(
        self,
        incident: Incident,
        decision: ApprovalDecisionRequest,
    ) -> GovernanceResult:
        approval = self.get_approval_for_incident(incident.incident_id)
        if approval is None:
            raise GovernancePreconditionError(
                "No approval request exists for this incident."
            )

        if approval.status != ApprovalStatus.PENDING:
            raise GovernancePreconditionError(
                "This approval request has already been decided."
            )

        approval.status = (
            ApprovalStatus.APPROVED
            if decision.approved
            else ApprovalStatus.REJECTED
        )
        approval.approver = decision.approver
        approval.reason = decision.reason
        approval.decided_at = datetime.now(timezone.utc)
        self._approvals[approval.approval_id] = approval
        database_store.save_approval(approval)

        incident_status = (
            IncidentStatus.INVESTIGATING.value
            if decision.approved
            else IncidentStatus.ESCALATED.value
        )
        incident_registry.update_approval_decision(approval, incident_status)
        message = (
            "Human approval granted; recovery may proceed."
            if decision.approved
            else "Human approval rejected; incident escalated."
        )
        return self._result(approval, incident_status, message)

    def _result(
        self,
        approval: ApprovalRecord,
        incident_status: str,
        message: str,
    ) -> GovernanceResult:
        return GovernanceResult(
            incident_id=approval.incident_id,
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            approval=approval.model_dump(mode="json"),
            incident_status=incident_status,
            message=message,
        )

    def reset(self):
        self._approvals.clear()


governance_service = GovernanceService()
