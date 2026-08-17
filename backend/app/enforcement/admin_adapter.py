from __future__ import annotations

from app.enforcement.capability_gateway import CapabilityGateway
from app.models.domain import OperationContext
from app.services.runtime_service import DEMO_WORKLOAD_ID


class AdminAdapter:
    def connect(self, workload_id: str = DEMO_WORKLOAD_ID):
        return self.gateway.enforce(
            workload_id, "admin_api.connect",
            OperationContext(operation="admin_connect"),
            lambda: {"connected": True, "simulated": True},
        )

    def __init__(self, gateway: CapabilityGateway) -> None:
        self.gateway = gateway
