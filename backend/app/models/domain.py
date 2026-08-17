from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class WorkloadState(str, Enum):
    NORMAL = "NORMAL"
    SUSPICIOUS = "SUSPICIOUS"
    CONTRACTED = "CONTRACTED"
    RECOVERING = "RECOVERING"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Decision(str, Enum):
    ALLOW = "ALLOW"
    ALLOW_TEMPORARILY = "ALLOW_TEMPORARILY"
    ALLOW_REDUCED_SCOPE = "ALLOW_REDUCED_SCOPE"
    RATE_LIMIT = "RATE_LIMIT"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
    DENY = "DENY"


class Capability(BaseModel):
    id: str
    name: str
    category: str
    resource: str
    action: str
    scope: str = "resource"
    criticality: int = Field(ge=0, le=10)
    privilege_level: int = Field(ge=0, le=10)
    reversibility: float = Field(ge=0, le=1)
    blast_radius_weight: float = Field(ge=0)
    immediate_impact_weight: float = Field(ge=0)
    attributes: list[str] = Field(default_factory=list)
    scopeable: bool = False
    allowed_reduced_scopes: list[str] = Field(default_factory=list)


class Workload(BaseModel):
    id: str
    name: str
    service_type: str
    status: str = "HEALTHY"
    risk_score: float = 20
    risk_level: RiskLevel = RiskLevel.LOW
    contract_id: str | None = None
    contraction_state: WorkloadState = WorkloadState.NORMAL
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class CapabilityContract(BaseModel):
    id: str
    workload_id: str
    version: int = 1
    verified_capabilities: list[str]
    restricted_by_default: list[str] = Field(default_factory=list)
    status: str = "VALID"
    created_at: datetime = Field(default_factory=utc_now)


class OperationContext(BaseModel):
    operation: str = Field(default="use", min_length=1, max_length=100)
    volume: int = 1
    rate_per_minute: int = 1
    destructive: bool = False
    data_sensitivity: int = Field(default=1, ge=0, le=10)
    service_availability_impact: int = Field(default=0, ge=0, le=10)
    security_control_impact: bool = False
    backup_recovery_impact: bool = False
    business_justification: str | None = Field(default=None, max_length=500)
    requested_scope: str | None = Field(default=None, max_length=200)


class BlastRadiusResult(BaseModel):
    current_blast_radius: float
    projected_blast_radius: float
    br_delta: float
    level: RiskLevel
    reasons: list[str]


class ImpactResult(BaseModel):
    impact_score: float
    impact_level: RiskLevel
    reversible: bool
    affected_resource: str
    estimated_scope: str
    reasons: list[str]


class AuthorizationResult(BaseModel):
    decision: Decision
    reason: str
    capability: str
    acquired: bool = False
    reduced_scope: str | None = None
    expires_at: datetime | None = None
    blast_radius: BlastRadiusResult
    immediate_impact: ImpactResult
    decision_latency_ms: float = 0
    blocked_before_acquisition: bool = False


class RiskEventRequest(BaseModel):
    event_type: str = Field(min_length=1, max_length=100)
    severity_multiplier: float = Field(default=1, ge=0.1, le=3)
    details: dict[str, Any] = Field(default_factory=dict, max_length=20)

    @field_validator("details")
    @classmethod
    def bound_detail_values(cls, details: dict[str, Any]) -> dict[str, Any]:
        if any(len(str(key)) > 100 or len(str(value)) > 500 for key, value in details.items()):
            raise ValueError("Risk event detail keys or values exceed the safe lab limit")
        return details


class CapabilityRequest(BaseModel):
    capability: str = Field(min_length=1, max_length=200)
    context: OperationContext = Field(default_factory=OperationContext)


class ContractRequest(BaseModel):
    verified_capabilities: list[str] = Field(max_length=100)
    restricted_by_default: list[str] = Field(default_factory=list, max_length=100)

    @field_validator("verified_capabilities", "restricted_by_default")
    @classmethod
    def bound_capability_names(cls, capabilities: list[str]) -> list[str]:
        if any(not name or len(name) > 200 for name in capabilities):
            raise ValueError("Capability names must contain 1-200 characters")
        return capabilities


class SimulationRequest(BaseModel):
    scenario: str = Field(default="all", min_length=1, max_length=50)
    reset: bool = True
