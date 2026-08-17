from __future__ import annotations

from app.enforcement.capability_gateway import CapabilityGateway
from app.models.domain import OperationContext
from app.services.runtime_service import DEMO_WORKLOAD_ID


class BackupAdapter:
    def __init__(self, gateway: CapabilityGateway) -> None:
        self.gateway = gateway

    def delete(self, workload_id: str = DEMO_WORKLOAD_ID):
        return self.gateway.enforce(
            workload_id, "backup.delete",
            OperationContext(
                operation="delete", destructive=True, backup_recovery_impact=True,
                service_availability_impact=10,
            ),
            lambda: {"deleted": True, "simulated": True},
        )
