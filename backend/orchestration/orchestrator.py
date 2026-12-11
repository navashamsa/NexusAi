from uuid import uuid4

from backend.agents.investigation_agent import investigation_agent
from backend.agents.monitoring_agent import monitoring_agent
from backend.agents.recovery_agent import recovery_agent
from backend.agents.validation_agent import validation_agent
from backend.models.incident import IncidentStatus
from backend.models.investigation import InvestigationMode
from backend.models.orchestration import OrchestrationResult
from backend.governance.governance_service import governance_service
from backend.services.incident_registry import incident_registry


class OrchestrationIncidentError(RuntimeError):
    """Raised when an orchestration incident cannot be found."""


class MultiAgentOrchestrator:
    def __init__(self):
        self.agent_id = "AGENT-005"
        self.agent_name = "Multi-Agent Orchestrator"

    @staticmethod
    def _dump(value):
        return value.model_dump(mode="json") if value is not None else None

    def run(
        self,
        incident_id: str | None = None,
        mode: InvestigationMode | None = None,
    ) -> OrchestrationResult:
        orchestration_id = f"ORCH-{uuid4().hex.upper()}"
        scan_result = monitoring_agent.scan()
        stages = ["monitoring"]

        selected_id = incident_id
        if selected_id is None and scan_result["incidents"]:
            selected_id = scan_result["incidents"][0].incident_id

        if selected_id is None:
            return OrchestrationResult(
                orchestration_id=orchestration_id,
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                status="completed",
                stages=stages,
                scan=self._dump_scan(scan_result),
                message="Monitoring completed; no active incidents found.",
            )

        incident = incident_registry.get_incident(selected_id)
        if incident is None:
            raise OrchestrationIncidentError(
                f"Incident {selected_id} not found."
            )

        investigation = None
        recovery = None
        validation = None
        governance = None

        if incident.status == IncidentStatus.OPEN:
            investigation_result = investigation_agent.investigate(
                incident,
                mode or InvestigationMode.DEMO,
            )
            investigation = self._dump(investigation_result)
            stages.append("investigation")
            incident = incident_registry.get_incident(selected_id)

        if incident.status == IncidentStatus.INVESTIGATING:
            recommended_action = recovery_agent.get_recommended_action(incident)
            if governance_service.requires_approval(recommended_action):
                existing_approval = governance_service.get_approval_for_incident(
                    incident.incident_id
                )
                if existing_approval is None or existing_approval.status.value == "pending":
                    governance_result = governance_service.request_approval(
                        incident,
                        recommended_action,
                    )
                    governance = self._dump(governance_result)
                    stages.append("governance")
                    incident = incident_registry.get_incident(selected_id)

        if incident.status == IncidentStatus.INVESTIGATING:
            recovery_result = recovery_agent.recover(incident)
            recovery = self._dump(recovery_result)
            stages.append("recovery")
            incident = incident_registry.get_incident(selected_id)

        if incident.status == IncidentStatus.RECOVERING:
            validation_result = validation_agent.validate(incident)
            validation = self._dump(validation_result)
            stages.append("validation")
            incident = incident_registry.get_incident(selected_id)

        status = "completed"
        if incident.status in (IncidentStatus.ESCALATED, IncidentStatus.RESOLVED):
            message = f"Orchestration completed with incident status {incident.status.value}."
        else:
            status = "stopped"
            message = (
                "Orchestration stopped before resolution; "
                f"incident remains {incident.status.value}."
            )

        return OrchestrationResult(
            orchestration_id=orchestration_id,
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            status=status,
            incident_id=selected_id,
            incident_status=incident.status.value,
            stages=stages,
            scan=self._dump_scan(scan_result),
            investigation=investigation,
            recovery=recovery,
            validation=validation,
            governance=governance,
            message=message,
        )

    @staticmethod
    def _dump_scan(scan_result):
        scan = dict(scan_result)
        scan["incidents"] = [
            incident.model_dump(mode="json")
            for incident in scan_result["incidents"]
        ]
        return scan


multi_agent_orchestrator = MultiAgentOrchestrator()
