from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.enforcement import CapabilityGateway, EnforcementDenied
from app.enforcement.database_adapter import DatabaseAdapter
from app.enforcement.network_adapter import NetworkAdapter
from app.models.domain import (
    CapabilityRequest,
    ContractRequest,
    RiskEventRequest,
    SimulationRequest,
)
from app.services.runtime_service import DEMO_WORKLOAD_ID, RuntimeService
from app.simulation import SimulationLab
from app.storage import Database

STATIC_DIR = Path(__file__).parent / "static"


class OrderRequest(BaseModel):
    item: str = Field(min_length=1, max_length=100)
    quantity: int = Field(default=1, ge=1, le=1000)


class PaymentRequest(BaseModel):
    amount: float = Field(gt=0, le=1_000_000)


def create_app(db_path: str | None = None) -> FastAPI:
    path = db_path or os.getenv("RADIUSLOCK_DB", "radiuslock.db")
    database = Database(path)
    runtime = RuntimeService(database)
    gateway = CapabilityGateway(runtime)
    orders = DatabaseAdapter(gateway)
    network = NetworkAdapter(gateway)
    lab = SimulationLab(runtime)
    operator_token = os.getenv("RADIUSLOCK_OPERATOR_TOKEN", "").strip()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        database.close()

    def require_operator(
        request: Request,
        supplied_token: str | None = Header(default=None, alias="X-RadiusLock-Operator-Token"),
    ) -> None:
        if operator_token:
            if not supplied_token or not secrets.compare_digest(supplied_token, operator_token):
                raise HTTPException(401, "A valid RadiusLock operator token is required")
            return
        client_host = request.client.host if request.client else ""
        if client_host not in {"127.0.0.1", "::1", "localhost", "testclient"}:
            raise HTTPException(
                403,
                "Management operations are loopback-only unless RADIUSLOCK_OPERATOR_TOKEN is configured",
            )

    app = FastAPI(
        title="RadiusLock",
        version="0.1.0",
        description="Risk-triggered authority contraction with consequence-weighted blast-radius authorization.",
        lifespan=lifespan,
    )
    app.state.database = database
    app.state.runtime = runtime
    app.state.lab = lab

    @app.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/styles.css", include_in_schema=False)
    def styles() -> FileResponse:
        return FileResponse(STATIC_DIR / "styles.css", media_type="text/css")

    @app.get("/app.js", include_in_schema=False)
    def script() -> FileResponse:
        return FileResponse(STATIC_DIR / "app.js", media_type="application/javascript")

    @app.get("/health")
    def health() -> dict[str, Any]:
        workload = runtime.workload()
        return {"status": "healthy", "workload": workload.name, "state": workload.contraction_state}

    @app.get("/api/workloads")
    def list_workloads():
        return runtime.workloads()

    @app.get("/api/workloads/{workload_id}")
    def get_workload(workload_id: str):
        try:
            return runtime.workload(workload_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.get("/api/workloads/{workload_id}/capabilities")
    def capabilities(workload_id: str):
        try:
            return runtime.capability_state(workload_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.post("/api/workloads/{workload_id}/risk-events", dependencies=[Depends(require_operator)])
    def risk_event(workload_id: str, request: RiskEventRequest):
        try:
            return runtime.apply_risk_event(workload_id, request)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get("/api/workloads/{workload_id}/contract")
    def get_contract(workload_id: str):
        try:
            return runtime.contract(workload_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.post("/api/workloads/{workload_id}/contract/validate")
    def validate_contract(workload_id: str, request: ContractRequest):
        try:
            runtime.workload(workload_id)
            return runtime.validate_contract_request(request)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.post("/api/workloads/{workload_id}/contract", dependencies=[Depends(require_operator)])
    def update_contract(workload_id: str, request: ContractRequest):
        try:
            return runtime.update_contract(workload_id, request)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/api/workloads/{workload_id}/capability-request", dependencies=[Depends(require_operator)])
    def request_capability(workload_id: str, request: CapabilityRequest):
        try:
            return runtime.evaluate(workload_id, request.capability, request.context)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/api/simulations/run", dependencies=[Depends(require_operator)])
    def run_simulation(request: SimulationRequest):
        try:
            return lab.run(request.scenario, request.reset)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get("/api/audit")
    def audit(limit: int = 100):
        return runtime.audit(max(1, min(limit, 500)))

    @app.get("/api/metrics")
    def metrics():
        return runtime.metrics()

    @app.get("/api/validation")
    def validation():
        return lab.latest_validation() or {"status": "NOT_RUN"}

    @app.get("/api/benchmark", dependencies=[Depends(require_operator)])
    def benchmark(iterations: int = 1000):
        return runtime.benchmark(iterations)

    @app.get("/orders")
    def list_orders():
        try:
            value, decision = orders.list_orders(DEMO_WORKLOAD_ID)
            return {"orders": value, "authorization": decision}
        except EnforcementDenied as exc:
            raise HTTPException(403, exc.result.model_dump(mode="json")) from exc

    @app.post("/orders")
    def create_order(request: OrderRequest):
        try:
            value, decision = orders.create_order(request.item, request.quantity, DEMO_WORKLOAD_ID)
            return {"order": value, "authorization": decision}
        except EnforcementDenied as exc:
            raise HTTPException(403, exc.result.model_dump(mode="json")) from exc

    @app.post("/payment")
    def payment(request: PaymentRequest):
        try:
            value, decision = network.payment(request.amount, DEMO_WORKLOAD_ID)
            return {"result": value, "authorization": decision}
        except EnforcementDenied as exc:
            raise HTTPException(403, exc.result.model_dump(mode="json")) from exc

    return app


app = create_app()
