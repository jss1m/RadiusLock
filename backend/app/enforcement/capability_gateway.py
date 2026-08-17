from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Callable
from typing import TypeVar

from app.models.domain import AuthorizationResult, Decision, OperationContext
from app.services.runtime_service import RuntimeService

T = TypeVar("T")


class EnforcementDenied(RuntimeError):
    def __init__(self, result: AuthorizationResult) -> None:
        super().__init__(result.reason)
        self.result = result


class CapabilityGateway:
    """The only path to protected demo resources; authorization always precedes execution."""

    def __init__(self, runtime: RuntimeService) -> None:
        self.runtime = runtime
        self._rate_windows: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    def enforce(
        self,
        workload_id: str,
        capability_id: str,
        context: OperationContext,
        protected_operation: Callable[[], T],
        enforced_scope: str | None = None,
    ) -> tuple[T, AuthorizationResult]:
        started = time.perf_counter_ns()
        result = self.runtime.evaluate(workload_id, capability_id, context)
        allowed = {Decision.ALLOW, Decision.ALLOW_TEMPORARILY, Decision.ALLOW_REDUCED_SCOPE}
        if result.decision == Decision.RATE_LIMIT:
            limit = int(
                self.runtime.authorization_engine.config["rate_limit_requests_per_minute"]
            )
            if not self._within_rate_limit(workload_id, capability_id, limit):
                raise EnforcementDenied(result)
            allowed.add(Decision.RATE_LIMIT)
        if result.decision == Decision.ALLOW_REDUCED_SCOPE and enforced_scope != result.reduced_scope:
            raise EnforcementDenied(result.model_copy(update={
                "decision": Decision.DENY,
                "reason": "Trusted adapter did not enforce the authorized reduced scope",
                "blocked_before_acquisition": True,
            }))
        if result.decision not in allowed:
            raise EnforcementDenied(result)
        try:
            value = protected_operation()
        except Exception:
            self.runtime.db.record_service_request(False, (time.perf_counter_ns() - started) / 1_000_000)
            raise
        self.runtime.db.record_service_request(True, (time.perf_counter_ns() - started) / 1_000_000)
        return value, result

    def _within_rate_limit(self, workload_id: str, capability_id: str, limit: int = 10) -> bool:
        now = time.monotonic()
        window = self._rate_windows[(workload_id, capability_id)]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= limit:
            return False
        window.append(now)
        return True
