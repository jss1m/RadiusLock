from __future__ import annotations

from app.config_loader import load_config
from app.models.domain import (
    BlastRadiusResult,
    Decision,
    ImpactResult,
    OperationContext,
    RiskLevel,
    Workload,
    WorkloadState,
)


class AuthorizationEngine:
    def __init__(self) -> None:
        self.config = load_config("authorization_policy.yaml")
        for configured_decision in self.config["rules"].values():
            Decision(configured_decision)

    def _decision(self, rule: str) -> Decision:
        return Decision(self.config["rules"][rule])

    def authorize(
        self,
        workload: Workload,
        capability_id: str,
        capability_is_effective: bool,
        capability_is_verified: bool,
        capability_grant_type: str | None,
        capability_scopeable: bool,
        allowed_reduced_scopes: set[str],
        blast: BlastRadiusResult,
        impact: ImpactResult,
        context: OperationContext,
    ) -> tuple[Decision, str, str | None]:
        policy = self.config
        if impact.impact_score >= policy["impact"]["critical"]:
            return self._decision("critical_impact"), "Critical Immediate Impact blocked before protected-resource execution", None
        if workload.contraction_state == WorkloadState.CONTRACTED and blast.br_delta >= policy["br_delta"]["high"]:
            return self._decision("contracted_high_br_delta"), "Adaptive Capability Contraction rejects high BRΔ re-expansion", None
        if blast.br_delta >= policy["br_delta"]["high"]:
            return self._decision("high_br_delta"), "Projected Blast-Radius Delta exceeds the high threshold", None
        if impact.impact_score >= policy["impact"]["high"]:
            return self._decision("high_impact"), "High Immediate Impact requires explicit human approval", None

        if capability_is_effective and capability_is_verified:
            if impact.impact_score >= policy["impact"]["medium"]:
                return self._decision("verified_medium_impact"), "Verified authority retained with consequence-aware rate limiting", None
            return self._decision("verified_low_impact"), "Verified capability with low Immediate Impact", None
        if capability_is_effective and capability_grant_type == Decision.ALLOW_TEMPORARILY.value:
            return self._decision("active_temporary_grant"), "Active time-bounded capability lease remains valid", None
        if (
            capability_is_effective
            and capability_grant_type == "PERMANENT"
            and workload.contraction_state == WorkloadState.NORMAL
            and impact.impact_score < policy["impact"]["medium"]
        ):
            return (
                self._decision("normal_explicit_grant"),
                "Explicit permanent grant is usable only while workload state is NORMAL",
                None,
            )
        if blast.br_delta >= policy["br_delta"]["medium"] and capability_scopeable:
            if context.requested_scope not in allowed_reduced_scopes:
                return (
                    self._decision("unverified_default"),
                    "Broad or unknown scope is not granted; request a configured reduced scope",
                    None,
                )
            reduced = context.requested_scope
            return self._decision("medium_scopeable"), "BRΔ permitted only with a reduced scope", reduced
        if blast.br_delta >= policy["br_delta"]["medium"] and context.business_justification:
            return self._decision("medium_with_justification"), "Business-justified medium BRΔ grant is time bounded", None
        if not capability_is_verified:
            return self._decision("unverified_default"), "Capability is outside the Verified Service Capability Contract", None
        if workload.risk_level in {RiskLevel.HIGH, RiskLevel.CRITICAL} and not capability_is_effective:
            return self._decision("high_risk_re_expansion"), "High workload risk prevents capability re-expansion", None
        return self._decision("verified_low_impact"), "Policy conditions satisfied", None
