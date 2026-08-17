from __future__ import annotations

from typing import Any

from app.enforcement.capability_gateway import CapabilityGateway
from app.models.domain import OperationContext
from app.services.runtime_service import DEMO_WORKLOAD_ID


class NetworkAdapter:
    """Simulated destinations only; no real outbound network operation occurs."""

    def __init__(self, gateway: CapabilityGateway) -> None:
        self.gateway = gateway

    def payment(self, amount: float, workload_id: str = DEMO_WORKLOAD_ID) -> tuple[dict[str, Any], Any]:
        return self.gateway.enforce(
            workload_id, "payment_api.connect", OperationContext(operation="charge", volume=1),
            lambda: {"payment": "accepted", "amount": amount, "simulated": True},
        )

    def internal_server(self, workload_id: str = DEMO_WORKLOAD_ID, scope: str | None = None) -> tuple[dict[str, Any], Any]:
        return self.gateway.enforce(
            workload_id, "internal_server.connect", OperationContext(operation="connect", requested_scope=scope),
            lambda: {"connected": True, "simulated": True, "scope": scope},
            enforced_scope=scope,
        )
