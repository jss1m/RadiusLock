from __future__ import annotations

import json
import statistics
import time
import tracemalloc
from datetime import datetime, timedelta, timezone
from typing import Any

from app.config_loader import load_config
from app.engines import (
    AuthorizationEngine,
    BlastRadiusEngine,
    ContractionEngine,
    ImmediateImpactEngine,
    RiskEngine,
)
from app.models.domain import (
    AuthorizationResult,
    Capability,
    CapabilityContract,
    ContractRequest,
    Decision,
    OperationContext,
    RiskEventRequest,
    Workload,
    WorkloadState,
)
from app.storage import Database

DEMO_WORKLOAD_ID = "order-service"
VERIFIED = ["orders_db.read", "orders_db.write", "payment_api.connect", "logs.write"]
RESTRICTED = [
    "admin_api.connect",
    "secret.admin.read",
    "backup.delete",
    "identity.admin.assume",
    "internal_server.connect",
]


class RuntimeService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.risk_engine = RiskEngine()
        self.contraction_engine = ContractionEngine()
        self.blast_engine = BlastRadiusEngine()
        self.impact_engine = ImmediateImpactEngine()
        self.authorization_engine = AuthorizationEngine()
        self.seed_if_empty()

    def seed_if_empty(self) -> None:
        has_workload = self.db.one("SELECT id FROM workloads LIMIT 1") is not None
        capabilities = [Capability.model_validate(item) for item in load_config("capabilities.yaml")["capabilities"]]
        for capability in capabilities:
            self.db.execute(
                "INSERT INTO capabilities(id,payload) VALUES (?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                (capability.id, capability.model_dump_json()),
            )
        if has_workload:
            return
        now = datetime.now(timezone.utc).isoformat()
        contract_id = "order-service-contract-v1"
        self.db.execute(
            "INSERT OR IGNORE INTO contracts(id,workload_id,version,verified,restricted,status,created_at) VALUES (?,?,?,?,?,?,?)",
            (contract_id, DEMO_WORKLOAD_ID, 1, json.dumps(VERIFIED), json.dumps(RESTRICTED), "VALID", now),
        )
        self.db.execute(
            "INSERT OR IGNORE INTO workloads(id,name,service_type,status,risk_score,risk_level,contract_id,contraction_state,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (DEMO_WORKLOAD_ID, "Order Service", "HTTP API", "HEALTHY", 20, "LOW", contract_id, "NORMAL", now, now),
        )
        for capability_id in VERIFIED + RESTRICTED:
            self.db.execute(
                "INSERT OR IGNORE INTO workload_capabilities(workload_id,capability_id,effective,grant_type) VALUES (?,?,1,'PERMANENT')",
                (DEMO_WORKLOAD_ID, capability_id),
            )
        self.db.audit("SYSTEM", "RadiusLock lab initialized with the Order Service workload", DEMO_WORKLOAD_ID)

    def reset_demo(self) -> None:
        self.db.reset()
        self.seed_if_empty()

    def catalog(self) -> dict[str, Capability]:
        return {
            row["id"]: Capability.model_validate_json(row["payload"])
            for row in self.db.all("SELECT id,payload FROM capabilities")
        }

    def workload(self, workload_id: str = DEMO_WORKLOAD_ID) -> Workload:
        row = self.db.one("SELECT * FROM workloads WHERE id=?", (workload_id,))
        if not row:
            raise KeyError(f"Workload not found: {workload_id}")
        return Workload.model_validate(row)

    def workloads(self) -> list[Workload]:
        return [Workload.model_validate(row) for row in self.db.all("SELECT * FROM workloads ORDER BY name")]

    def contract(self, workload_id: str = DEMO_WORKLOAD_ID) -> CapabilityContract:
        workload = self.workload(workload_id)
        row = self.db.one("SELECT * FROM contracts WHERE id=?", (workload.contract_id,))
        if not row:
            raise KeyError("Workload has no contract")
        return CapabilityContract(
            id=row["id"], workload_id=row["workload_id"], version=row["version"],
            verified_capabilities=json.loads(row["verified"]),
            restricted_by_default=json.loads(row["restricted"]), status=row["status"],
            created_at=row["created_at"],
        )

    def validate_contract_request(self, request: ContractRequest) -> dict[str, Any]:
        known = set(self.catalog())
        verified = set(request.verified_capabilities)
        restricted = set(request.restricted_by_default)
        errors: list[str] = []
        unknown = sorted((verified | restricted) - known)
        overlap = sorted(verified & restricted)
        duplicate_verified = len(request.verified_capabilities) != len(verified)
        duplicate_restricted = len(request.restricted_by_default) != len(restricted)
        if unknown:
            errors.append(f"Unknown capabilities: {', '.join(unknown)}")
        if overlap:
            errors.append(f"Capabilities cannot be both verified and restricted: {', '.join(overlap)}")
        if duplicate_verified:
            errors.append("Verified capabilities must not contain duplicates")
        if duplicate_restricted:
            errors.append("Restricted capabilities must not contain duplicates")
        if not verified:
            errors.append("A service contract must preserve at least one verified capability")
        return {"valid": not errors, "errors": errors, "verified_count": len(verified), "restricted_count": len(restricted)}

    def update_contract(self, workload_id: str, request: ContractRequest) -> CapabilityContract:
        validation = self.validate_contract_request(request)
        if not validation["valid"]:
            raise ValueError("; ".join(validation["errors"]))
        previous = self.contract(workload_id)
        version = previous.version + 1
        contract_id = f"{workload_id}-contract-v{version}"
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            "INSERT INTO contracts(id,workload_id,version,verified,restricted,status,created_at) VALUES (?,?,?,?,?,?,?)",
            (contract_id, workload_id, version, json.dumps(request.verified_capabilities), json.dumps(request.restricted_by_default), "VALID", now),
        )
        self.db.execute("UPDATE workloads SET contract_id=?,updated_at=? WHERE id=?", (contract_id, now, workload_id))
        self.db.audit("CONTRACT", f"Verified Service Capability Contract updated to v{version}", workload_id, version=version)
        workload = self.workload(workload_id)
        if workload.contraction_state == WorkloadState.CONTRACTED:
            self._contract(workload_id, workload.risk_score)
        return self.contract(workload_id)

    def capability_state(self, workload_id: str = DEMO_WORKLOAD_ID) -> dict[str, Any]:
        # Time-bounded re-expansion fails closed when its lease expires.
        now = datetime.now(timezone.utc).isoformat()
        expired = self.db.all(
            "SELECT capability_id FROM workload_capabilities WHERE workload_id=? AND effective=1 AND expires_at IS NOT NULL AND expires_at<=?",
            (workload_id, now),
        )
        for item in expired:
            self.db.execute(
                "UPDATE workload_capabilities SET effective=0 WHERE workload_id=? AND capability_id=?",
                (workload_id, item["capability_id"]),
            )
            self.db.audit(
                "CAPABILITY_EXPIRED", f"Temporary capability expired: {item['capability_id']}",
                workload_id, capability=item["capability_id"],
            )
        rows = self.db.all(
            "SELECT capability_id,effective,grant_type,expires_at FROM workload_capabilities WHERE workload_id=? ORDER BY capability_id",
            (workload_id,),
        )
        contract = self.contract(workload_id)
        granted = [row["capability_id"] for row in rows]
        effective = [row["capability_id"] for row in rows if row["effective"]]
        verified = contract.verified_capabilities
        return {
            "granted": granted,
            "verified": verified,
            "effective": effective,
            "contracted": sorted(set(granted) - set(effective)),
            "unverified_granted": sorted(set(granted) - set(verified)),
            "grant_details": {
                row["capability_id"]: {
                    "effective": bool(row["effective"]),
                    "grant_type": row["grant_type"],
                    "expires_at": row["expires_at"],
                }
                for row in rows
            },
            "pending_re_expansion": [
                row["capability_id"]
                for row in self.db.all(
                    "SELECT capability_id FROM pending_approvals WHERE workload_id=? AND status='PENDING' ORDER BY id DESC",
                    (workload_id,),
                )
            ],
        }

    def apply_risk_event(self, workload_id: str, event: RiskEventRequest) -> dict[str, Any]:
        workload = self.workload(workload_id)
        previous = workload.risk_score
        score, level = self.risk_engine.apply_event(previous, event.event_type, event.severity_multiplier)
        if workload.contraction_state == WorkloadState.CONTRACTED:
            state = WorkloadState.CONTRACTED
        elif score >= self.risk_engine.suspicious_threshold:
            state = WorkloadState.SUSPICIOUS
        else:
            state = workload.contraction_state
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            "UPDATE workloads SET risk_score=?,risk_level=?,contraction_state=?,updated_at=? WHERE id=?",
            (score, level.value, state.value, now, workload_id),
        )
        self.db.audit("RISK", f"Risk score {previous:g} → {score:g}", workload_id, event=event.event_type, details=event.details)
        removed: list[str] = []
        if score >= self.risk_engine.contraction_threshold and workload.contraction_state != WorkloadState.CONTRACTED:
            removed = self._contract(workload_id, score)
        return {
            "previous_score": previous,
            "risk_score": score,
            "risk_level": level,
            "state": self.workload(workload_id).contraction_state,
            "removed_capabilities": removed,
        }

    def _contract(self, workload_id: str, risk_score: float) -> list[str]:
        state = self.capability_state(workload_id)
        effective, removed = self.contraction_engine.contract(set(state["granted"]), set(state["verified"]), self.catalog())
        for capability_id in state["granted"]:
            self.db.execute(
                "UPDATE workload_capabilities SET effective=? WHERE workload_id=? AND capability_id=?",
                (1 if capability_id in effective else 0, workload_id, capability_id),
            )
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            "UPDATE workloads SET contraction_state='CONTRACTED',updated_at=? WHERE id=?",
            (now, workload_id),
        )
        self.db.audit(
            "CONTRACTION", "Adaptive Capability Contraction applied", workload_id,
            risk_score=risk_score, removed=sorted(removed), preserved=sorted(effective),
        )
        for capability_id in sorted(removed):
            self.db.audit(
                "CAPABILITY_REMOVED", f"Capability removed from Effective Authority: {capability_id}",
                workload_id, capability=capability_id, risk_score=risk_score,
                reason="Outside the active Verified Service Capability Contract during contraction",
            )
        return sorted(removed)

    def evaluate(self, workload_id: str, capability_id: str, context: OperationContext) -> AuthorizationResult:
        started = time.perf_counter_ns()
        catalog = self.catalog()
        if capability_id not in catalog:
            raise ValueError(f"Unknown capability: {capability_id}")
        workload = self.workload(workload_id)
        state = self.capability_state(workload_id)
        effective = set(state["effective"])
        verified = set(state["verified"])
        grant = state["grant_details"].get(capability_id, {})
        capability = catalog[capability_id]
        blast = self.blast_engine.calculate(effective, capability, catalog)
        impact = self.impact_engine.evaluate(capability, context, capability_id in verified)
        decision, reason, reduced_scope = self.authorization_engine.authorize(
            workload, capability_id, capability_id in effective, capability_id in verified,
            grant.get("grant_type"), capability.scopeable,
            set(capability.allowed_reduced_scopes), blast, impact, context,
        )
        acquired = False
        expires_at = (
            datetime.fromisoformat(grant["expires_at"])
            if decision == Decision.ALLOW_TEMPORARILY and grant.get("expires_at")
            else None
        )
        if capability_id not in effective and decision in {Decision.ALLOW, Decision.ALLOW_TEMPORARILY}:
            acquired = True
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=self.authorization_engine.config["temporary_grant_seconds"]) if decision == Decision.ALLOW_TEMPORARILY else None
            self.db.execute(
                "INSERT INTO workload_capabilities(workload_id,capability_id,effective,grant_type,expires_at) VALUES (?,?,1,?,?) ON CONFLICT(workload_id,capability_id) DO UPDATE SET effective=1,grant_type=excluded.grant_type,expires_at=excluded.expires_at",
                (workload_id, capability_id, decision.value, expires_at.isoformat() if expires_at else None),
            )
            self.db.audit(
                "RE_EXPANSION", f"Controlled Capability Re-Expansion approved: {capability_id}",
                workload_id, capability=capability_id, grant_type=decision.value,
                expires_at=expires_at.isoformat() if expires_at else None,
            )
        elif decision == Decision.REQUIRE_APPROVAL:
            self.db.execute(
                "INSERT INTO pending_approvals(created_at,workload_id,capability_id,status,context) VALUES (?,?,?,'PENDING',?)",
                (datetime.now(timezone.utc).isoformat(), workload_id, capability_id, context.model_dump_json()),
            )
        elif decision == Decision.ALLOW_REDUCED_SCOPE:
            self.db.audit(
                "REDUCED_SCOPE", f"One-operation reduced scope authorized: {capability_id}",
                workload_id, capability=capability_id, scope=reduced_scope,
            )
        latency_ms = round((time.perf_counter_ns() - started) / 1_000_000, 4)
        blocked = capability_id not in effective and not acquired and decision in {Decision.DENY, Decision.REQUIRE_APPROVAL, Decision.RATE_LIMIT}
        result = AuthorizationResult(
            decision=decision, reason=reason, capability=capability_id, acquired=acquired,
            reduced_scope=reduced_scope, expires_at=expires_at, blast_radius=blast,
            immediate_impact=impact, decision_latency_ms=latency_ms,
            blocked_before_acquisition=blocked,
        )
        self._record_decision(workload_id, result)
        return result

    def _record_decision(self, workload_id: str, result: AuthorizationResult) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            "INSERT INTO decisions(created_at,workload_id,capability_id,decision,br_delta,impact_score,latency_ms,blocked_before_acquisition,reason) VALUES (?,?,?,?,?,?,?,?,?)",
            (now, workload_id, result.capability, result.decision.value, result.blast_radius.br_delta,
             result.immediate_impact.impact_score, result.decision_latency_ms,
             int(result.blocked_before_acquisition), result.reason),
        )
        self.db.audit(
            "AUTHORIZATION", f"{result.capability}: {result.decision.value}", workload_id,
            br_delta=result.blast_radius.br_delta, projected=result.blast_radius.projected_blast_radius,
            impact=result.immediate_impact.impact_score, blocked_before_acquisition=result.blocked_before_acquisition,
        )

    def benchmark(self, iterations: int = 1000) -> dict[str, float | int]:
        iterations = max(10, min(iterations, 5000))
        catalog = self.catalog()
        capability = catalog["orders_db.read"]
        effective = set(VERIFIED)
        workload = self.workload()
        context = OperationContext(operation="read")
        durations: list[float] = []
        baseline_cpu_start = time.process_time()
        baseline_wall_start = time.perf_counter()
        for _ in range(iterations):
            pass
        baseline_cpu = time.process_time() - baseline_cpu_start
        baseline_wall = time.perf_counter() - baseline_wall_start
        tracemalloc.start()
        cpu_start = time.process_time()
        wall_start = time.perf_counter()
        for _ in range(iterations):
            started = time.perf_counter_ns()
            blast = self.blast_engine.calculate(effective, capability, catalog)
            impact = self.impact_engine.evaluate(capability, context, True)
            self.authorization_engine.authorize(
                workload, capability.id, True, True, "PERMANENT", False, set(),
                blast, impact, context
            )
            durations.append((time.perf_counter_ns() - started) / 1_000_000)
        wall = time.perf_counter() - wall_start
        cpu = time.process_time() - cpu_start
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        ordered = sorted(durations)

        def percentile(fraction: float) -> float:
            index = min(len(ordered) - 1, int((len(ordered) - 1) * fraction))
            return ordered[index]

        return {
            "iterations": iterations,
            "p50_ms": round(statistics.median(ordered), 4),
            "p95_ms": round(percentile(0.95), 4),
            "p99_ms": round(percentile(0.99), 4),
            "throughput_per_second": round(iterations / wall, 2),
            "cpu_time_ms": round(cpu * 1000, 2),
            "baseline_loop_cpu_ms": round(baseline_cpu * 1000, 4),
            "estimated_cpu_overhead_ms": round(max(0, cpu - baseline_cpu) * 1000, 4),
            "estimated_wall_overhead_per_decision_ms": round(
                max(0, wall - baseline_wall) / iterations * 1000, 6
            ),
            "cpu_utilization_single_core_percent": round((cpu / wall) * 100, 2) if wall else 0,
            "peak_memory_kib": round(peak / 1024, 2),
        }

    def metrics(self) -> dict[str, Any]:
        workload = self.workload()
        state = self.capability_state()
        service = self.db.one("SELECT * FROM service_metrics WHERE id=1") or {"successful": 0, "failed": 0, "total_latency_ms": 0}
        total = service["successful"] + service["failed"]
        decision_rows = self.db.all("SELECT decision,COUNT(*) count FROM decisions GROUP BY decision")
        decisions = {row["decision"].lower(): row["count"] for row in decision_rows}
        last_decision = self.db.one(
            "SELECT capability_id,decision,br_delta,impact_score,blocked_before_acquisition "
            "FROM decisions ORDER BY id DESC LIMIT 1"
        )
        pre_execution_blocks = self.db.one(
            "SELECT COUNT(*) count FROM decisions WHERE blocked_before_acquisition=1"
        )["count"]
        high_impact_blocks = self.db.one(
            "SELECT COUNT(*) count FROM decisions "
            "WHERE impact_score>=70 AND decision IN ('DENY','REQUIRE_APPROVAL','RATE_LIMIT')"
        )["count"]
        current_br = self.blast_engine.total_score(set(state["effective"]), self.catalog())
        return {
            "workload": workload.model_dump(mode="json"),
            "contract": self.contract().model_dump(mode="json"),
            "capabilities": state,
            "blast_radius": {
                "current": current_br,
                "last_projected": (
                    round(current_br + last_decision["br_delta"], 2)
                    if last_decision else current_br
                ),
                "last_delta": last_decision["br_delta"] if last_decision else 0,
            },
            "service_health": {
                "availability_percent": round(service["successful"] / total * 100, 2) if total else 100,
                "successful_requests": service["successful"], "failed_requests": service["failed"],
                "average_latency_ms": round(service["total_latency_ms"] / total, 3) if total else 0,
                "status": "HEALTHY" if not total or service["successful"] / total >= 0.95 else "DEGRADED",
            },
            "protection": {
                "pre_execution_blocks": pre_execution_blocks,
                "high_impact_blocks": high_impact_blocks,
            },
            "last_authorization": last_decision,
            "enforcement": decisions,
        }

    def audit(self, limit: int = 200) -> list[dict[str, Any]]:
        rows = self.db.all("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,))
        for row in rows:
            row["details"] = json.loads(row["details"])
        return rows
