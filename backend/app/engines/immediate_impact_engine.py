from __future__ import annotations

from app.config_loader import load_config
from app.models.domain import Capability, ImpactResult, OperationContext, RiskLevel


class ImmediateImpactEngine:
    def __init__(self) -> None:
        self.config = load_config("impact_weights.yaml")

    def evaluate(
        self,
        capability: Capability,
        context: OperationContext,
        in_verified_contract: bool,
    ) -> ImpactResult:
        cfg = self.config
        weights = cfg["factors"]
        score = capability.immediate_impact_weight
        reasons: list[str] = []
        if context.destructive:
            score += weights["destructive"]
            reasons.append("Operation is destructive")
        if context.volume >= cfg["mass_operation_volume"]:
            score += weights["mass_operation"]
            reasons.append("Operation affects a mass scope")
        if context.rate_per_minute >= cfg["high_rate_per_minute"]:
            score += weights["high_rate"]
            reasons.append("Operation rate exceeds the safe baseline")
        if capability.reversibility < 0.5 or (context.destructive and capability.reversibility < 0.8):
            score += weights["irreversible"]
            reasons.append("Consequences are difficult to reverse")
        if context.data_sensitivity >= 7:
            score += weights["sensitive_data"]
            reasons.append("Sensitive data is affected")
        if context.service_availability_impact >= 7:
            score += weights["service_availability"]
            reasons.append("Service availability may be materially affected")
        if context.security_control_impact:
            score += weights["security_control"]
            reasons.append("Security controls may be modified")
        if context.backup_recovery_impact:
            score += weights["backup_recovery"]
            reasons.append("Recovery infrastructure may be affected")
        if not in_verified_contract:
            score += weights["contract_deviation"]
            reasons.append("Operation deviates from the Verified Service Capability Contract")
        score += min(10, capability.criticality * 0.8)
        score = round(min(100, score), 2)
        if not reasons:
            reasons.append("Operation is within the normal verified service profile")
        return ImpactResult(
            impact_score=score,
            impact_level=self._level(score),
            reversible=capability.reversibility >= 0.5 and not context.destructive,
            affected_resource=capability.resource,
            estimated_scope="mass_operation" if context.volume >= cfg["mass_operation_volume"] else "single_operation",
            reasons=reasons,
        )

    def _level(self, score: float) -> RiskLevel:
        thresholds = self.config["thresholds"]
        if score >= thresholds["critical"]:
            return RiskLevel.CRITICAL
        if score >= thresholds["high"]:
            return RiskLevel.HIGH
        if score >= thresholds["medium"]:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW
