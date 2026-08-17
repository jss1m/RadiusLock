from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from app.enforcement import CapabilityGateway, EnforcementDenied
from app.enforcement.backup_adapter import BackupAdapter
from app.enforcement.network_adapter import NetworkAdapter
from app.enforcement.secrets_adapter import SecretsAdapter
from app.models.domain import Decision, OperationContext, RiskEventRequest, WorkloadState

ROOT = Path(__file__).resolve().parents[1]


def trigger_contraction(runtime) -> None:
    runtime.apply_risk_event(
        "order-service", RiskEventRequest(event_type="credential_access_attempt")
    )


def test_hadatha_evidence_package_is_complete():
    evidence_dir = ROOT / "docs" / "hadatha"
    expected = {
        "PROJECT_SUMMARY.md",
        "INNOVATION.md",
        "VALIDATION_RESULTS.md",
        "TECHNICAL_ARCHITECTURE.md",
        "FEASIBILITY.md",
        "LIMITATIONS.md",
        "DEMO_GUIDE.md",
        "EVIDENCE_INDEX.md",
    }
    assert {path.name for path in evidence_dir.glob("*.md")} == expected

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Functional Defensive MVP / Research Prototype" in readme
    assert "Runtime Authority Resilience Layer" in readme
    assert "LICENSE NOT SELECTED" in readme


def test_risk_threshold_boundaries(runtime):
    assert runtime.risk_engine.level(69) == "MEDIUM"
    assert runtime.risk_engine.level(70) == "HIGH"
    assert runtime.risk_engine.level(71) == "HIGH"

    runtime.db.execute(
        "UPDATE workloads SET risk_score=68,risk_level='MEDIUM' WHERE id='order-service'"
    )
    below = runtime.apply_risk_event(
        "order-service",
        RiskEventRequest(event_type="unexpected_process", severity_multiplier=0.1),
    )
    assert below["risk_score"] == 69.8
    assert below["state"] != WorkloadState.CONTRACTED

    runtime.db.execute(
        "UPDATE workloads SET risk_score=69,risk_level='MEDIUM',contraction_state='NORMAL' WHERE id='order-service'"
    )
    at_or_above = runtime.apply_risk_event(
        "order-service",
        RiskEventRequest(event_type="unexpected_process", severity_multiplier=0.1),
    )
    assert at_or_above["risk_score"] == 70.8
    assert at_or_above["state"] == WorkloadState.CONTRACTED


def test_repeated_high_risk_events_do_not_duplicate_contraction(runtime):
    trigger_contraction(runtime)
    runtime.apply_risk_event(
        "order-service", RiskEventRequest(event_type="security_control_change")
    )
    assert runtime.workload().risk_score == 100
    assert runtime.workload().contraction_state == WorkloadState.CONTRACTED
    count = runtime.db.one(
        "SELECT COUNT(*) count FROM audit WHERE event_type='CONTRACTION'"
    )["count"]
    assert count == 1


def test_removed_admin_authority_is_unenforceable(runtime, gateway):
    before_touched = False

    def initially_protected_admin_resource():
        nonlocal before_touched
        before_touched = True
        return "normal-state-access"

    _, before_decision = gateway.enforce(
        "order-service",
        "admin_api.connect",
        OperationContext(operation="admin_connect"),
        initially_protected_admin_resource,
    )
    assert before_decision.decision == Decision.ALLOW
    assert before_touched is True

    trigger_contraction(runtime)
    touched = False

    def protected_admin_resource():
        nonlocal touched
        touched = True
        return "should-not-run"

    with pytest.raises(EnforcementDenied) as exc:
        gateway.enforce(
            "order-service",
            "admin_api.connect",
            OperationContext(operation="admin_connect", security_control_impact=True),
            protected_admin_resource,
        )
    assert exc.value.result.decision == Decision.REQUIRE_APPROVAL
    assert touched is False
    assert "admin_api.connect" not in runtime.capability_state()["effective"]


def test_unverified_request_creates_pending_approval(runtime):
    trigger_contraction(runtime)
    result = runtime.evaluate(
        "order-service", "secret.admin.read", OperationContext(operation="read")
    )
    assert result.decision == Decision.REQUIRE_APPROVAL
    assert "secret.admin.read" in runtime.capability_state()["pending_re_expansion"]
    assert "secret.admin.read" not in runtime.capability_state()["effective"]


def test_secret_and_backup_adapters_fail_closed_after_contraction(runtime, gateway):
    trigger_contraction(runtime)
    with pytest.raises(EnforcementDenied) as secret_denial:
        SecretsAdapter(gateway).read_admin()
    with pytest.raises(EnforcementDenied) as backup_denial:
        BackupAdapter(gateway).delete()
    assert secret_denial.value.result.decision == Decision.REQUIRE_APPROVAL
    assert backup_denial.value.result.decision == Decision.DENY
    state = runtime.capability_state()["effective"]
    assert "secret.admin.read" not in state
    assert "backup.delete" not in state


def test_temporary_re_expansion_is_usable_then_expires(runtime):
    trigger_contraction(runtime)
    request = OperationContext(
        operation="admin_connect", business_justification="time-bounded incident response"
    )
    granted = runtime.evaluate("order-service", "admin_api.connect", request)
    assert granted.decision == Decision.ALLOW_TEMPORARILY
    assert granted.acquired is True
    assert granted.expires_at is not None
    assert "admin_api.connect" in runtime.capability_state()["effective"]

    active = runtime.evaluate("order-service", "admin_api.connect", OperationContext(operation="admin_connect"))
    assert active.decision == Decision.ALLOW_TEMPORARILY
    assert active.expires_at == granted.expires_at

    expired_at = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    runtime.db.execute(
        "UPDATE workload_capabilities SET expires_at=? WHERE workload_id=? AND capability_id=?",
        (expired_at, "order-service", "admin_api.connect"),
    )
    assert "admin_api.connect" not in runtime.capability_state()["effective"]
    after_expiry = runtime.evaluate(
        "order-service", "admin_api.connect", OperationContext(operation="admin_connect")
    )
    assert after_expiry.decision == Decision.REQUIRE_APPROVAL
    events = [item["event_type"] for item in runtime.audit()]
    assert "RE_EXPANSION" in events
    assert "CAPABILITY_EXPIRED" in events


def test_reduced_scope_never_grants_broad_capability(runtime):
    trigger_contraction(runtime)
    adapter = NetworkAdapter(CapabilityGateway(runtime))
    response, result = adapter.internal_server(scope="single-host/read-only")
    assert result.decision == Decision.ALLOW_REDUCED_SCOPE
    assert response["scope"] == "single-host/read-only"
    assert result.acquired is False
    assert "internal_server.connect" not in runtime.capability_state()["effective"]


def test_broad_scopeable_request_is_not_executed(runtime):
    trigger_contraction(runtime)
    adapter = NetworkAdapter(CapabilityGateway(runtime))
    with pytest.raises(EnforcementDenied) as exc:
        adapter.internal_server()
    assert exc.value.result.decision == Decision.REQUIRE_APPROVAL
    assert "internal_server.connect" not in runtime.capability_state()["effective"]

    with pytest.raises(EnforcementDenied) as invalid_scope:
        adapter.internal_server(scope="all-hosts/administrator")
    assert invalid_scope.value.result.decision == Decision.REQUIRE_APPROVAL
    assert "internal_server.connect" not in runtime.capability_state()["effective"]


def test_rate_limit_is_enforced_before_resource_call(runtime, gateway):
    trigger_contraction(runtime)
    executions = 0

    def protected_write():
        nonlocal executions
        executions += 1
        return executions

    context = OperationContext(
        operation="bulk_write", data_sensitivity=7, service_availability_impact=7
    )
    decisions = []
    for _ in range(10):
        _, result = gateway.enforce(
            "order-service", "orders_db.write", context, protected_write
        )
        decisions.append(result.decision)
    with pytest.raises(EnforcementDenied):
        gateway.enforce(
            "order-service", "orders_db.write", context, protected_write
        )
    assert set(decisions) == {Decision.RATE_LIMIT}
    assert executions == 10


def test_backup_and_admin_have_materially_higher_br_delta_than_logs(runtime):
    catalog = runtime.catalog()
    current = set()
    log = runtime.blast_engine.calculate(current, catalog["logs.write"], catalog)
    admin = runtime.blast_engine.calculate(current, catalog["identity.admin.assume"], catalog)
    backup = runtime.blast_engine.calculate(current, catalog["backup.delete"], catalog)
    assert 0 <= log.br_delta <= log.projected_blast_radius <= 100
    assert admin.br_delta >= 50
    assert backup.br_delta >= 50
    assert admin.br_delta > log.br_delta * 5
    assert backup.br_delta > log.br_delta * 5


def test_audit_records_risk_contraction_and_removed_capabilities(runtime):
    trigger_contraction(runtime)
    events = runtime.audit()
    types = {event["event_type"] for event in events}
    assert {"RISK", "CONTRACTION", "CAPABILITY_REMOVED"} <= types
    removed = [event for event in events if event["event_type"] == "CAPABILITY_REMOVED"]
    assert len(removed) == 5


def test_api_docs_validation_and_service_survival(tmp_path, api_client_factory):
    client = api_client_factory(tmp_path / "release-api.db")
    assert client.get("/docs").status_code == 200
    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    assert "/api/workloads/{workload_id}/capability-request" in openapi.json()["paths"]

    risk = client.post(
        "/api/workloads/order-service/risk-events",
        json={"event_type": "credential_access_attempt"},
    )
    assert risk.status_code == 200
    assert risk.json()["state"] == "CONTRACTED"
    responses = [
        client.get("/health"),
        client.get("/orders"),
        client.post("/orders", json={"item": "quoted-' OR 1=1 --", "quantity": 1}),
        client.post("/payment", json={"amount": 5.25}),
    ]
    assert [response.status_code for response in responses] == [200, 200, 200, 200]
    assert responses[2].json()["order"]["item"] == "quoted-' OR 1=1 --"


def test_api_rejects_unknown_event_and_unbounded_order_input(tmp_path, api_client_factory):
    client = api_client_factory(tmp_path / "validation-api.db")
    unknown = client.post(
        "/api/workloads/order-service/risk-events", json={"event_type": "not-supported"}
    )
    oversized = client.post("/orders", json={"item": "x" * 101, "quantity": 1})
    oversized_event = client.post(
        "/api/workloads/order-service/risk-events",
        json={"event_type": "unexpected_process", "details": {"note": "x" * 501}},
    )
    missing_contract = client.post(
        "/api/workloads/missing/contract/validate",
        json={"verified_capabilities": ["orders_db.read"]},
    )
    assert unknown.status_code == 400
    assert oversized.status_code == 422
    assert oversized_event.status_code == 422
    assert missing_contract.status_code == 404


def test_operator_token_protects_management_mutations(tmp_path, monkeypatch, api_client_factory):
    monkeypatch.setenv("RADIUSLOCK_OPERATOR_TOKEN", "test-only-operator-token")
    client = api_client_factory(tmp_path / "operator-api.db")
    payload = {"event_type": "credential_access_attempt"}
    assert client.post(
        "/api/workloads/order-service/risk-events", json=payload
    ).status_code == 401
    allowed = client.post(
        "/api/workloads/order-service/risk-events",
        json=payload,
        headers={"X-RadiusLock-Operator-Token": "test-only-operator-token"},
    )
    assert allowed.status_code == 200
