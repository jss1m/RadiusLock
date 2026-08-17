from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.enforcement.capability_gateway import CapabilityGateway
from app.models.domain import OperationContext
from app.services.runtime_service import DEMO_WORKLOAD_ID


class DatabaseAdapter:
    def __init__(self, gateway: CapabilityGateway) -> None:
        self.gateway = gateway

    def list_orders(self, workload_id: str = DEMO_WORKLOAD_ID) -> tuple[list[dict[str, Any]], Any]:
        def read() -> list[dict[str, Any]]:
            return self.gateway.runtime.db.all("SELECT * FROM orders ORDER BY id")

        return self.gateway.enforce(workload_id, "orders_db.read", OperationContext(operation="read"), read)

    def create_order(self, item: str, quantity: int, workload_id: str = DEMO_WORKLOAD_ID) -> tuple[dict[str, Any], Any]:
        def write() -> dict[str, Any]:
            order_id = self.gateway.runtime.db.execute(
                "INSERT INTO orders(item,quantity,status,created_at) VALUES (?,?,?,?)",
                (item, quantity, "created", datetime.now(timezone.utc).isoformat()),
            )
            return self.gateway.runtime.db.one("SELECT * FROM orders WHERE id=?", (order_id,)) or {}

        return self.gateway.enforce(workload_id, "orders_db.write", OperationContext(operation="insert", volume=1), write)

    def mass_delete(self, count: int, workload_id: str = DEMO_WORKLOAD_ID) -> tuple[int, Any]:
        def destructive_write() -> int:
            return self.gateway.runtime.db.execute("DELETE FROM orders WHERE id IN (SELECT id FROM orders LIMIT ?)", (count,))

        context = OperationContext(
            operation="delete", volume=count, rate_per_minute=count, destructive=True,
            service_availability_impact=9, data_sensitivity=7,
        )
        return self.gateway.enforce(workload_id, "orders_db.write", context, destructive_write)
