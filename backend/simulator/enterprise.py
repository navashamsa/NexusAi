
from threading import RLock

from backend.models.service import (
    EnterpriseService,
    ServiceStatus,
    ServiceType,
)


class EnterpriseSimulator:

    def __init__(self):
        self._lock = RLock()
        self._services: dict[str, EnterpriseService] = {}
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


enterprise_simulator = EnterpriseSimulator()
