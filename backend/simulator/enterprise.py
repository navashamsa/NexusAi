
from threading import RLock

from backend.models.service import (
    EnterpriseService,
    ServiceStatus,
    ServiceType,
)


from datetime import datetime, timezone

from backend.models.failure import FailureType
from backend.models.recovery import RecoveryAction

from backend.models.event import (
    OperationalEvent,
    EventType,
    EventSeverity,
)

from backend.simulator.failure_engine import (
    get_failure_definition,
)


class EnterpriseSimulator:


    def __init__(self):
        self._lock = RLock()
        self._services: dict[str, EnterpriseService] = {}
        self._events: list[OperationalEvent] = []
        self._baseline_response_times: dict[str, int] = {}

        self.initialize_services()


    def initialize_services(self):
        services = [
            EnterpriseService(
                service_id="SVC-001",
                name="Order Processing",
                description="Processes customer orders",
                service_type=ServiceType.API,
                response_time_ms=120,
            ),
            EnterpriseService(
                service_id="SVC-002",
                name="Payment Gateway",
                description="Processes payment transactions",
                service_type=ServiceType.INTEGRATION,
                response_time_ms=180,
            ),
            EnterpriseService(
                service_id="SVC-003",
                name="Inventory Service",
                description="Manages product inventory",
                service_type=ServiceType.DATABASE,
                response_time_ms=90,
            ),
            EnterpriseService(
                service_id="SVC-004",
                name="Notification Service",
                description="Handles email and notifications",
                service_type=ServiceType.APPLICATION,
                response_time_ms=150,
            ),
        ]


        with self._lock:
            self._services = {
                service.service_id: service
                for service in services
            }

            self._baseline_response_times = {
                service.service_id: service.response_time_ms
                for service in services
            }


    def get_all_services(self):
        with self._lock:
            return [
                service.model_copy(deep=True)
                for service in self._services.values()
            ]

    def get_service(self, service_id: str):
        with self._lock:
            service = self._services.get(service_id)

            if service is None:
                return None

            return service.model_copy(deep=True)

    def get_summary(self):
        services = self.get_all_services()

        return {
            "total_services": len(services),
            "healthy": sum(
                s.status == ServiceStatus.HEALTHY
                for s in services
            ),
            "degraded": sum(
                s.status == ServiceStatus.DEGRADED
                for s in services
            ),
            "failed": sum(
                s.status == ServiceStatus.FAILED
                for s in services
            ),
            "recovering": sum(
                s.status == ServiceStatus.RECOVERING
                for s in services
            ),
        }



    def inject_failure(
        self,
        service_id: str,
        failure_type: FailureType
    ):
        with self._lock:
            service = self._services.get(service_id)

            if service is None:
                return None

            definition = get_failure_definition(
                failure_type
            )

            service.status = definition["status"]
            service.response_time_ms = definition[
                "response_time_ms"
            ]
            service.error_count += 1

            service.last_error = (
                f'{definition["code"]}: '
                f'{definition["message"]}'
            )

            service.last_checked = datetime.now(
                timezone.utc
            )

            event = OperationalEvent(
                service_id=service_id,
                event_type=EventType.FAILURE_INJECTED,
                severity=definition["severity"],
                message=service.last_error,
                details={
                    "failure_type": failure_type.value,
                    "error_code": definition["code"],
                    "service_name": service.name,
                },
            )

            self._events.append(event)

            return {
                "message": "Failure injected successfully",
                "service": service.model_copy(deep=True),
                "event": event.model_copy(deep=True),
            }


    def restart_service(self, service_id: str):
        with self._lock:
            service = self._services.get(service_id)

            if service is None:
                return None

            service.status = ServiceStatus.HEALTHY
            service.response_time_ms = (
                self._baseline_response_times[service_id]
            )

            service.restart_count += 1
            service.last_error = None

            service.last_checked = datetime.now(
                timezone.utc
            )

            event = OperationalEvent(
                service_id=service_id,
                event_type=EventType.SERVICE_RESTARTED,
                severity=EventSeverity.INFO,
                message=f"{service.name} restarted",
                details={
                    "restart_count": service.restart_count
                },
            )

            self._events.append(event)

            return {
                "message": "Service restarted successfully",
                "service": service.model_copy(deep=True),
                "event": event.model_copy(deep=True),
            }

    def execute_recovery(
        self,
        service_id: str,
        action: RecoveryAction,
    ):
        with self._lock:
            service = self._services.get(service_id)

            if service is None:
                return None

            is_remediation = action not in (
                RecoveryAction.RUN_LATENCY_DIAGNOSTICS,
                RecoveryAction.ESCALATE_HUMAN,
            )

            if is_remediation:
                service.status = ServiceStatus.HEALTHY
                service.response_time_ms = (
                    self._baseline_response_times[service_id]
                )
                service.last_error = None

                if action == RecoveryAction.RESTART_SERVICE:
                    service.restart_count += 1

            service.last_checked = datetime.now(timezone.utc)

            if action == RecoveryAction.ESCALATE_HUMAN:
                message = "Recovery escalated for human investigation"
                severity = EventSeverity.WARNING
                executed = False
            elif action == RecoveryAction.RUN_LATENCY_DIAGNOSTICS:
                message = "Latency diagnostics recorded"
                severity = EventSeverity.INFO
                executed = True
            else:
                message = f"Recovery action executed: {action.value}"
                severity = EventSeverity.INFO
                executed = True

            event = OperationalEvent(
                service_id=service_id,
                event_type=EventType.RECOVERY_EXECUTED,
                severity=severity,
                message=message,
                details={
                    "recovery_action": action.value,
                    "executed": executed,
                },
            )
            self._events.append(event)

            return {
                "message": message,
                "executed": executed,
                "service": service.model_copy(deep=True),
                "event": event.model_copy(deep=True),
            }



    def get_events(self):
        with self._lock:
            return [
                event.model_copy(deep=True)
                for event in reversed(self._events)
            ]

    def reset(self):
        with self._lock:
            self.initialize_services()
            self._events.clear()

            self._events.append(
                OperationalEvent(
                    event_type=EventType.SIMULATOR_RESET,
                    severity=EventSeverity.INFO,
                    message="Enterprise simulator reset",
                )
            )

            return {
                "message": "Simulator reset successfully",
                "summary": self.get_summary(),
            }





enterprise_simulator = EnterpriseSimulator()


