from __future__ import annotations

from app.models.domain import ContractRequest, OperationContext, RiskEventRequest


def test_contract_validation_accepts_known_disjoint_capabilities(runtime):
    result = runtime.validate_contract_request(
        ContractRequest(verified_capabilities=["orders_db.read"], restricted_by_default=["backup.delete"])
    )
    assert result["valid"] is True


def test_contract_validation_rejects_unknown_and_overlap(runtime):
    result = runtime.validate_contract_request(
        ContractRequest(verified_capabilities=["orders_db.read", "unknown"], restricted_by_default=["orders_db.read"])
    )
    assert result["valid"] is False
    assert len(result["errors"]) == 2


def test_contract_validation_rejects_duplicate_capabilities(runtime):
    result = runtime.validate_contract_request(
        ContractRequest(
            verified_capabilities=["orders_db.read", "orders_db.read"],
            restricted_by_default=["backup.delete", "backup.delete"],
        )
    )
    assert result["valid"] is False
    assert len(result["errors"]) == 2


def test_contract_versioning(runtime):
    updated = runtime.update_contract(
        "order-service",
        ContractRequest(
            verified_capabilities=["orders_db.read", "orders_db.write", "logs.write"],
            restricted_by_default=["identity.admin.assume"],
        ),
    )
    assert updated.version == 2
    assert runtime.workload().contract_id.endswith("v2")


def test_high_risk_triggers_contraction_and_preserves_core(runtime):
    result = runtime.apply_risk_event(
        "order-service", RiskEventRequest(event_type="credential_access_attempt")
    )
    state = runtime.capability_state()
    assert result["state"] == "CONTRACTED"
    assert set(state["effective"]) == {"orders_db.read", "orders_db.write", "payment_api.connect", "logs.write"}
    assert "identity.admin.assume" in state["contracted"]


def test_admin_role_has_larger_delta_than_log_write(runtime):
    catalog = runtime.catalog()
    current = {"orders_db.read"}
    admin = runtime.blast_engine.calculate(current, catalog["identity.admin.assume"], catalog)
    log = runtime.blast_engine.calculate(current, catalog["logs.write"], catalog)
    assert admin.br_delta > log.br_delta
    assert admin.projected_blast_radius > log.projected_blast_radius


def test_normal_write_is_low_impact(runtime):
    cap = runtime.catalog()["orders_db.write"]
    result = runtime.impact_engine.evaluate(cap, OperationContext(operation="insert", volume=1), True)
    assert result.impact_level == "LOW"


def test_mass_destructive_write_is_critical(runtime):
    cap = runtime.catalog()["orders_db.write"]
    result = runtime.impact_engine.evaluate(
        cap,
        OperationContext(operation="delete", volume=500_000, rate_per_minute=500_000, destructive=True, data_sensitivity=8, service_availability_impact=9),
        True,
    )
    assert result.impact_level == "CRITICAL"
    assert result.impact_score >= 90


def test_verified_low_risk_operation_allowed(runtime):
    result = runtime.evaluate("order-service", "orders_db.read", OperationContext(operation="read"))
    assert result.decision == "ALLOW"
