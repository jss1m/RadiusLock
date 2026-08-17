from __future__ import annotations

from app.config_loader import load_config
from app.models.domain import Capability


class ContractionEngine:
    def __init__(self) -> None:
        self.config = load_config("contraction_policy.yaml")

    def contract(
        self,
        granted: set[str],
        verified: set[str],
        catalog: dict[str, Capability],
    ) -> tuple[set[str], set[str]]:
        if self.config["preserve_verified"]:
            effective = granted & verified
        else:
            effective = set(granted)

        unsafe = set(self.config.get("temporarily_unsafe_categories", []))
        effective = {
            capability_id
            for capability_id in effective
            if capability_id in catalog and catalog[capability_id].category not in unsafe
        }
        removed = granted - effective
        return effective, removed
