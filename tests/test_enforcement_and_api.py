from __future__ import annotations

import pytest
from app.enforcement import EnforcementDenied
from app.enforcement.database_adapter import DatabaseAdapter
from app.models.domain import OperationContext, RiskEventRequest


def contract(runtime):
    runtime.apply_risk_event("order-service", RiskEventRequest(event_type="credential_access_attempt"))


def test_high_br_delta_blocked_before_acquisition(runtime):
    contract(runtime)
    before = set(runtime.capability_state()["effective"])
    result = runtime.evaluate(
        "order-service", "identity.admin.assume",
        OperationContext(operation="assume_role", security_control_impact=True, data_sensitivity=10),
    )
    after = set(runtime.capability_state()["effective"])
    assert result.decision == "DENY"
    assert result.blocked_before_acquisition is True
    assert before == after
    assert "identity.admin.assume" not in after


def test_denied_operation_never_reaches_protected_resource(runtime, gateway):
    contract(runtime)
    touched = False

    def protected():
        nonlocal touched
        touched = True
        return "bad"

    with pytest.raises(EnforcementDenied):
        gateway.enforce(
            "order-service", "identity.admin.assume",
            OperationContext(operation="assume_role", security_control_impact=True, data_sensitivity=10),
            protected,
        )
    assert touched is False


def test_mass_delete_using_existing_authority_is_blocked(runtime, gateway):
    adapter = DatabaseAdapter(gateway)
    adapter.create_order("preserve-me", 1)
    contract(runtime)
    before = runtime.db.one("SELECT COUNT(*) count FROM orders")["count"]
    with pytest.raises(EnforcementDenied) as exc:
        adapter.mass_delete(500_000)
    after = runtime.db.one("SELECT COUNT(*) count FROM orders")["count"]
    assert exc.value.result.immediate_impact.impact_level == "CRITICAL"
    assert before == after


def test_core_service_survives_contraction(runtime, gateway):
    adapter = DatabaseAdapter(gateway)
    contract(runtime)
    created, _ = adapter.create_order("still-running", 2)
    orders, _ = adapter.list_orders()
    assert created["item"] == "still-running"
    assert len(orders) == 1


def test_full_validation_lab_passes(runtime):
    from app.simulation import SimulationLab

    result = SimulationLab(runtime).run("all", reset=True, benchmark_iterations=100)
    assert result["status"] == "PASS"
    assert result["service_continuity"]["availability_percent"] == 100
    assert result["pre_execution_enforcement"]["false_allows"] == 0
    assert (
        result["pre_execution_enforcement"][
            "protected_resources_reached_by_denied_requests"
        ]
        == 0
    )
    assert result["pre_execution_enforcement"]["identity_admin"][
        "protected_resource_reached"
    ] is False
    assert result["immediate_impact_protection"]["protected_resource_executed"] is False
    normal = result["immediate_impact_protection"]["normal_operation"]
    mass = result["immediate_impact_protection"]["mass_operation"]
    assert normal["decision"] == "ALLOW"
    assert normal["impact_level"] == "LOW"
    assert mass["decision"] == "DENY"
    assert mass["impact_level"] == "CRITICAL"
    assert mass["br_delta"] == 0


def test_rest_api_end_to_end(tmp_path, api_client_factory):
    client = api_client_factory(tmp_path / "api.db")
    assert client.get("/health").status_code == 200
    assert client.post("/orders", json={"item": "api-order", "quantity": 1}).status_code == 200
    risk = client.post(
        "/api/workloads/order-service/risk-events",
        json={"event_type": "credential_access_attempt"},
    )
    assert risk.status_code == 200
    assert risk.json()["state"] == "CONTRACTED"
    assert client.get("/orders").status_code == 200
    denied = client.post(
        "/api/workloads/order-service/capability-request",
        json={"capability": "identity.admin.assume", "context": {"operation": "assume_role", "security_control_impact": True}},
    )
    assert denied.status_code == 200
    assert denied.json()["decision"] == "DENY"
    metrics = client.get("/api/metrics").json()
    assert metrics["blast_radius"]["last_delta"] > 0
    assert metrics["protection"]["pre_execution_blocks"] == 1
    assert metrics["contract"]["version"] == 1


def test_competition_console_is_served(tmp_path, api_client_factory):
    client = api_client_factory(tmp_path / "competition-console.db")
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert "Hadatha Demo" in dashboard.text
    assert "Verified Service Capability Contract" in dashboard.text
    assert "Functional Defensive MVP" in dashboard.text
