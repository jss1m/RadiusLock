from __future__ import annotations

from app.config_loader import load_config
from app.models.domain import BlastRadiusResult, Capability, RiskLevel

REASON_LABELS = {
    "critical_asset": "Adds reachability to a critical asset",
    "admin_privilege": "Introduces administrative authority",
    "credential_access": "Adds access to privileged credentials",
    "control_plane": "Adds access to a critical control plane",
    "lateral_destination": "Creates a new lateral movement path",
    "backup_control": "Adds authority over recovery infrastructure",
    "security_control": "Adds security-control modification ability",
    "new_trust_relationship": "Creates a new trust relationship",
}


class BlastRadiusEngine:
    def __init__(self) -> None:
        self.config = load_config("blast_radius_weights.yaml")

    def capability_score(self, capability: Capability) -> float:
        factors = self.config["base_factors"]
        attribute_weights = self.config["attributes"]
        score = capability.blast_radius_weight
        score += capability.criticality * factors["criticality"]
        score += capability.privilege_level * factors["privilege_level"]
        score += sum(attribute_weights.get(name, 0) for name in capability.attributes)
        return score

    def total_score(self, capability_ids: set[str], catalog: dict[str, Capability]) -> float:
        # Diminishing aggregation keeps the lab score comparable on a 0-100 scale.
        raw = sum(self.capability_score(catalog[item]) for item in capability_ids if item in catalog)
        return round(
            min(
                float(self.config["score_cap"]),
                raw * float(self.config["normalization_factor"]),
            ),
            2,
        )

    def calculate(
        self,
        current_ids: set[str],
        requested: Capability,
        catalog: dict[str, Capability],
    ) -> BlastRadiusResult:
        current = self.total_score(current_ids, catalog)
        projected_ids = current_ids | {requested.id}
        projected = self.total_score(projected_ids, catalog)
        delta = round(max(0, projected - current), 2)
        reasons = [REASON_LABELS[name] for name in requested.attributes if name in REASON_LABELS]
        if requested.id in current_ids:
            reasons = ["Capability is already present in Effective Authority"]
        elif not reasons:
            reasons = [f"Adds {requested.action} authority over {requested.resource}"]
        return BlastRadiusResult(
            current_blast_radius=current,
            projected_blast_radius=projected,
            br_delta=delta,
            level=self._level(delta),
            reasons=reasons,
        )

    def _level(self, score: float) -> RiskLevel:
        levels = self.config["levels"]
        if score >= levels["critical"]:
            return RiskLevel.CRITICAL
        if score >= levels["high"]:
            return RiskLevel.HIGH
        if score >= levels["medium"]:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW
