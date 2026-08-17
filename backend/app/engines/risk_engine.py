from __future__ import annotations

from app.config_loader import load_config
from app.models.domain import RiskLevel


class RiskEngine:
    def __init__(self) -> None:
        self.config = load_config("risk_weights.yaml")

    def apply_event(self, current_score: float, event_type: str, severity_multiplier: float = 1) -> tuple[float, RiskLevel]:
        if event_type not in self.config["events"]:
            raise ValueError(f"Unknown safe simulation event: {event_type}")
        severity_multiplier = max(0.1, min(3.0, float(severity_multiplier)))
        increment = self.config["events"][event_type] * severity_multiplier
        score = round(max(0, min(100, current_score + increment)), 2)
        return score, self.level(score)

    def level(self, score: float) -> RiskLevel:
        thresholds = self.config["thresholds"]
        if score >= thresholds["critical"]:
            return RiskLevel.CRITICAL
        if score >= thresholds["high"]:
            return RiskLevel.HIGH
        if score >= thresholds["medium"]:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW

    @property
    def contraction_threshold(self) -> float:
        return float(self.config["contraction_threshold"])

    @property
    def suspicious_threshold(self) -> float:
        return float(self.config["suspicious_threshold"])
