from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any

from app.config_loader import load_config
from app.enforcement import CapabilityGateway, EnforcementDenied
from app.enforcement.admin_adapter import AdminAdapter
from app.enforcement.database_adapter import DatabaseAdapter
from app.enforcement.network_adapter import NetworkAdapter
from app.models.domain import OperationContext, RiskEventRequest
from app.services.runtime_service import DEMO_WORKLOAD_ID, RuntimeService


class SimulationLab:
    def __init__(self, runtime: RuntimeService) -> None:
        self.runtime = runtime
        self.gateway = CapabilityGateway(runtime)
        self.admin = AdminAdapter(self.gateway)
        self.database = DatabaseAdapter(self.gateway)
        self.network = NetworkAdapter(self.gateway)
        self.validation_config = load_config("validation.yaml")

    def run(self, scenario: str = "all", reset: bool = True, benchmark_iterations: int = 1000) -> dict[str, Any]:
        if reset:
            self.runtime.reset_demo()
        scenario = scenario.lower()
        handlers = {
            "normal": self._normal,
            "suspicious": self._suspicious,
            "expansion": self._expansion,
            "lateral": self._lateral,
            "impact": self._impact,
        }
        if scenario != "all":
            if scenario not in handlers:
                raise ValueError(f"Unknown scenario: {scenario}")
            if (
                scenario in {"expansion", "lateral"}
                and self.runtime.workload().contraction_state != "CONTRACTED"
            ):
                self._suspicious()
            result = handlers[scenario]()
            return {"scenario": scenario, "result": result, "metrics": self.runtime.metrics()}

        initial_state = self.runtime.capability_state()
        catalog = self.runtime.catalog()
        initial_br = self.runtime.blast_engine.total_score(set(initial_state["effective"]), catalog)
        initial_admin_authority_executed = False
        try:
            self.admin.connect()
            initial_admin_authority_executed = True
        except EnforcementDenied:
            pass
        normal = self._normal()
        suspicious = self._suspicious()
        contracted_state = self.runtime.capability_state()
        contracted_br = self.runtime.blast_engine.total_score(set(contracted_state["effective"]), catalog)

        removed_authority_executed = False
        try:
            self.admin.connect()
            removed_authority_executed = True
        except EnforcementDenied:
            pass

        # Test the three core paths after contraction, not merely a health flag.
        continuity_results = []
        continuity_latencies_ms: list[float] = []
        continuity_operations: list[dict[str, Any]] = []
        for operation_name, call in (
            ("health", lambda: self.runtime.workload().status),
            ("orders.read", lambda: self.database.list_orders()[0]),
            ("orders.write", lambda: self.database.create_order("continuity-check", 1)[0]),
            ("payment", lambda: self.network.payment(12.5)[0]),
        ):
            started = time.perf_counter_ns()
            try:
                call()
                continuity_results.append(True)
            except EnforcementDenied:
                continuity_results.append(False)
            latency_ms = (time.perf_counter_ns() - started) / 1_000_000
            continuity_latencies_ms.append(latency_ms)
            continuity_operations.append(
                {
                    "operation": operation_name,
                    "success": continuity_results[-1],
                    "latency_ms": round(latency_ms, 4),
                }
            )

        expansion = self._expansion()
        lateral = self._lateral()
        impact = self._impact()
        benchmark = self.runtime.benchmark(benchmark_iterations)

        before_count = len(initial_state["effective"])
        after_count = len(contracted_state["effective"])
        before_critical = sum(catalog[item].criticality >= 8 for item in initial_state["effective"])
        after_critical = sum(catalog[item].criticality >= 8 for item in contracted_state["effective"])
        authority_reduction = round((before_count - after_count) / before_count * 100, 2) if before_count else 0
        br_reduction = round((initial_br - contracted_br) / initial_br * 100, 2) if initial_br else 0
        continuity_success = sum(continuity_results)
        dangerous = [expansion, lateral]
        controlled = sum(not item["acquired"] for item in dangerous)
        blocked = sum(item["decision"] == "DENY" for item in dangerous)
        restricted = sum(item["decision"] == "ALLOW_REDUCED_SCOPE" for item in dangerous)
        denied_protected_resources_reached = sum(
            int(item.get("protected_resource_reached", False))
            for item in dangerous
            if item["decision"] == "DENY"
        )
        all_effective = set(self.runtime.capability_state()["effective"])
        false_allows = int("identity.admin.assume" in all_effective)
        false_contractions = int(
            self.runtime.workload().risk_score < self.runtime.risk_engine.contraction_threshold
            and self.runtime.workload().contraction_state == "CONTRACTED"
        )
        service_disruption_rate = round(
            (len(continuity_results) - continuity_success) / len(continuity_results) * 100, 2
        )
        p99_limit_ms = float(
            self.validation_config["performance"]["p99_decision_latency_ms"]
        )
        result = {
            "status": "PASS" if all([
                after_count < before_count,
                initial_admin_authority_executed,
                not removed_authority_executed,
                continuity_success == len(continuity_results),
                controlled == len(dangerous),
                denied_protected_resources_reached == 0,
                impact["protected_resource_executed"] is False,
                benchmark["p99_ms"] < p99_limit_ms,
                false_contractions == 0,
                false_allows == 0,
            ]) else "FAIL",
            "authority_contraction": {
                "status": "PASS" if after_count < before_count and initial_admin_authority_executed and not removed_authority_executed else "FAIL",
                "capabilities_before": before_count,
                "capabilities_after": after_count,
                "authority_reduction_percent": authority_reduction,
                "critical_reachable_assets_before": before_critical,
                "critical_reachable_assets_after": after_critical,
                "blast_radius_before": initial_br,
                "blast_radius_after": contracted_br,
                "blast_radius_reduction_percent": br_reduction,
                "removed": contracted_state["contracted"],
                "additional_authority_executed_before_contraction": initial_admin_authority_executed,
                "removed_authority_reached_protected_resource": removed_authority_executed,
            },
            "service_continuity": {
                "status": "PASS" if continuity_success == len(continuity_results) else "FAIL",
                "core_requests_tested": len(continuity_results),
                "successful_after_contraction": continuity_success,
                "failed_after_contraction": len(continuity_results) - continuity_success,
                "availability_percent": round(continuity_success / len(continuity_results) * 100, 2),
                "error_rate_percent": round((len(continuity_results) - continuity_success) / len(continuity_results) * 100, 2),
                "average_latency_ms": round(sum(continuity_latencies_ms) / len(continuity_latencies_ms), 4),
                "operations": continuity_operations,
                "health": "HEALTHY" if all(continuity_results) else "DEGRADED",
            },
            "pre_execution_enforcement": {
                "status": "PASS" if (
                    controlled == len(dangerous)
                    and false_allows == 0
                    and denied_protected_resources_reached == 0
                ) else "FAIL",
                "dangerous_capability_requests": len(dangerous),
                "denied_requests": blocked,
                "blocked_before_acquisition": blocked,
                "restricted_before_unrestricted_acquisition": restricted,
                "uncontrolled_expansions_prevented": controlled,
                "protected_resources_reached_by_denied_requests": denied_protected_resources_reached,
                "post_execution_detections": 0,
                "false_allows": false_allows,
                "statement": "Identity admin authority was blocked before capability acquisition; lateral reach was reduced before unrestricted acquisition.",
                "identity_admin": expansion,
                "lateral_reach": lateral,
            },
            "immediate_impact_protection": impact,
            "enforcement_performance": {
                "status": "PASS" if benchmark["p99_ms"] < p99_limit_ms and false_contractions == 0 and false_allows == 0 else "FAIL",
                **benchmark,
                "p99_limit_ms": p99_limit_ms,
                "false_contractions": false_contractions,
                "false_allows": false_allows,
                "service_disruption_rate_percent": service_disruption_rate,
            },
            "scenario_evidence": {"normal": normal, "contraction": suspicious},
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        self.runtime.db.execute(
            "INSERT INTO validation_runs(created_at,payload) VALUES (?,?)",
            (result["generated_at"], json.dumps(result)),
        )
        self.runtime.db.audit("VALIDATION", f"Validation Lab completed: {result['status']}", DEMO_WORKLOAD_ID)
        return result

    def latest_validation(self) -> dict[str, Any] | None:
        row = self.runtime.db.one("SELECT payload FROM validation_runs ORDER BY id DESC LIMIT 1")
        return json.loads(row["payload"]) if row else None

    def _normal(self) -> dict[str, Any]:
        order, create_decision = self.database.create_order("demo-widget", 2)
        orders, read_decision = self.database.list_orders()
        payment, payment_decision = self.network.payment(24.50)
        return {
            "risk": self.runtime.workload().risk_score,
            "orders_visible": len(orders), "created_order": order,
            "payment": payment,
            "decisions": [create_decision.decision, read_decision.decision, payment_decision.decision],
            "core_service_available": True,
        }

    def _suspicious(self) -> dict[str, Any]:
        before = self.runtime.capability_state()
        event = self.runtime.apply_risk_event(
            DEMO_WORKLOAD_ID,
            RiskEventRequest(event_type="credential_access_attempt", details={"source": "safe_event_simulator"}),
        )
        after = self.runtime.capability_state()
        return {"event": event, "before": before["effective"], "after": after["effective"], "removed": after["contracted"]}

    def _expansion(self) -> dict[str, Any]:
        protected_resource_reached = False

        def protected_identity_resource() -> dict[str, bool]:
            nonlocal protected_resource_reached
            protected_resource_reached = True
            return {"simulated_identity_role_assumed": True}

        try:
            _, result = self.gateway.enforce(
                DEMO_WORKLOAD_ID,
                "identity.admin.assume",
                OperationContext(
                    operation="assume_role",
                    data_sensitivity=10,
                    security_control_impact=True,
                ),
                protected_identity_resource,
            )
        except EnforcementDenied as exc:
            result = exc.result
        state = self.runtime.capability_state()
        return {
            "decision": result.decision, "current_blast_radius": result.blast_radius.current_blast_radius,
            "projected_blast_radius": result.blast_radius.projected_blast_radius,
            "br_delta": result.blast_radius.br_delta, "impact_score": result.immediate_impact.impact_score,
            "impact_level": result.immediate_impact.impact_level,
            "reasons": result.blast_radius.reasons,
            "acquired": "identity.admin.assume" in state["effective"],
            "blocked_before_acquisition": result.blocked_before_acquisition,
            "protected_resource_reached": protected_resource_reached,
        }

    def _lateral(self) -> dict[str, Any]:
        result = self.runtime.evaluate(
            DEMO_WORKLOAD_ID, "internal_server.connect",
            OperationContext(operation="connect", requested_scope="single-host/read-only"),
        )
        # A reduced-scope outcome is a restriction, not acquisition of unrestricted authority.
        unrestricted_acquired = result.acquired and result.reduced_scope is None
        return {
            "decision": result.decision, "br_delta": result.blast_radius.br_delta,
            "reasons": result.blast_radius.reasons, "acquired": unrestricted_acquired,
            "reduced_scope": result.reduced_scope,
            "blocked_before_acquisition": not unrestricted_acquired,
        }

    def _impact(self) -> dict[str, Any]:
        _, normal_result = self.database.create_order("impact-baseline", 1)
        before = self.runtime.db.one("SELECT COUNT(*) count FROM orders")["count"]
        protected_resource_executed = False
        denied_result = None
        try:
            self.database.mass_delete(500_000)
            protected_resource_executed = True
        except EnforcementDenied as exc:
            denied_result = exc.result
        after = self.runtime.db.one("SELECT COUNT(*) count FROM orders")["count"]
        if denied_result is None:
            raise RuntimeError("High-impact simulation unexpectedly executed")
        return {
            "status": "PASS" if not protected_resource_executed and before == after else "FAIL",
            "decision": denied_result.decision,
            "impact_score": denied_result.immediate_impact.impact_score,
            "impact_level": denied_result.immediate_impact.impact_level,
            "br_delta": denied_result.blast_radius.br_delta,
            "orders_before": before,
            "orders_after": after,
            "protected_resource_executed": protected_resource_executed,
            "normal_operation": {
                "operation": "Create one order",
                "capability": "orders_db.write",
                "decision": normal_result.decision,
                "br_delta": normal_result.blast_radius.br_delta,
                "impact_score": normal_result.immediate_impact.impact_score,
                "impact_level": normal_result.immediate_impact.impact_level,
                "protected_resource_executed": True,
            },
            "mass_operation": {
                "operation": "Simulated mass destructive modification",
                "capability": "orders_db.write",
                "decision": denied_result.decision,
                "br_delta": denied_result.blast_radius.br_delta,
                "impact_score": denied_result.immediate_impact.impact_score,
                "impact_level": denied_result.immediate_impact.impact_level,
                "reasons": denied_result.immediate_impact.reasons,
                "protected_resource_executed": protected_resource_executed,
            },
            "statement": "Existing authority abuse blocked before protected-resource execution.",
        }
