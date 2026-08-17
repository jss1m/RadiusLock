from __future__ import annotations

from app.enforcement.capability_gateway import CapabilityGateway
from app.models.domain import OperationContext
from app.services.runtime_service import DEMO_WORKLOAD_ID


class SecretsAdapter:
    def __init__(self, gateway: CapabilityGateway) -> None:
        self.gateway = gateway

    def read_admin(self, workload_id: str = DEMO_WORKLOAD_ID):
        # The protected value is an inert marker, never a real credential.
        return self.gateway.enforce(
            workload_id, "secret.admin.read", OperationContext(operation="read", data_sensitivity=10),
            lambda: "SIMULATED_SECRET_MARKER",
        )
