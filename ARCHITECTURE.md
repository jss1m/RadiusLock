# RadiusLock Architecture

## Purpose

RadiusLock is a local defensive research MVP that demonstrates risk-triggered authority contraction and consequence-aware, pre-execution capability authorization. It enforces only the protected operations routed through its trusted application adapters.

## Components

- **Domain models** (`backend/app/models/domain.py`) define workloads, explicit capabilities, versioned contracts, operation context, BRΔ and impact evidence, and authorization results.
- **Risk Engine** maps allow-listed safe event types to a bounded 0–100 risk score and deterministic risk level.
- **Contraction Engine** derives Effective Authority from Granted Authority, the Verified Service Capability Contract, and configured temporarily unsafe categories.
- **BRΔ Engine** computes separate current and projected 0–100 blast-radius scores and explains the difference.
- **Immediate Impact Engine** evaluates consequence available through existing authority, including destructive volume, rate, reversibility, sensitivity, availability, controls, and recovery.
- **Authorization Engine** combines risk, contract membership, current grant type, BRΔ, impact, justification, and requested scope into one of six decisions.
- **Runtime Service** orchestrates persistence, contract versioning, contraction, controlled re-expansion, expiry, audit, metrics, and benchmarking.
- **Capability Gateway** invokes authorization before any protected callback. Its adapters implement database, network, secret, administration, backup, reduced-scope, and rate-limit behavior.
- **Validation Lab** executes deterministic safe scenarios and derives PASS/FAIL from measured evidence.
- **FastAPI/API and static console** expose the local lab, OpenAPI documentation, Order Service, evidence, and management operations.

## Data Flow

```text
Safe Risk Event
  → RiskEngine
  → bounded risk/state update
  → ContractionEngine at threshold
  → persisted Effective Authority + audit

Capability / operation request
  → load workload, active contract, grant lease, Effective Authority
  → BRΔ calculation
  → Immediate Impact calculation
  → AuthorizationEngine
  → persist decision/audit/pending request or approved lease
  → CapabilityGateway enforcement
  → protected callback only for an enforceable outcome
```

## Authorization and Enforcement Ordering

`CapabilityGateway.enforce` calls `RuntimeService.evaluate` before invoking the protected callable. A new full capability is persisted only for `ALLOW` or `ALLOW_TEMPORARILY`. A reduced-scope decision is deliberately not added to Effective Authority; the trusted adapter must present the exact enforced scope for that operation. `REQUIRE_APPROVAL` creates a pending record but provides no execution authority. `DENY` never changes the capability set.

Temporary leases have an expiry timestamp. Every capability-state read prunes expired effective leases and records a `CAPABILITY_EXPIRED` audit event. There is no automatic restoration of historical authority when risk changes.

## Authority Sets

- **Granted Authority** — capabilities assigned historically to the workload.
- **Verified Authority** — capabilities in the active explicit contract.
- **Effective Authority** — unexpired capabilities currently eligible for policy evaluation.
- **Contracted Authority** — Granted minus Effective.
- **Pending Re-Expansion** — requests requiring an external human decision; they are not effective grants.

An Effective entry is still evaluated on every operation. Contract membership, lease type, risk, and Immediate Impact remain part of the decision. Explicit permanent grants outside the service contract are usable only for low-impact operations while the workload is `NORMAL`; they are not learned from behavior. This deliberate lab condition makes the before/after contraction enforcement change directly testable. Once risk changes state, the same unverified authority requires a new policy decision and contraction removes it at the high-risk threshold.

## Persistence

SQLite is initialized automatically. It stores workloads, capability metadata, workload grants and leases, immutable contract versions, pending approvals, decisions, audit events, demo orders, service counters, and validation evidence. SQL parameters are bound rather than interpolated from API input. The database is a generated local artifact and is excluded from Git.

SQLite is not a tamper-resistant security ledger and has no migration framework in this MVP. Schema creation is additive with `CREATE TABLE IF NOT EXISTS`.

The local database uses WAL journaling and `synchronous=NORMAL` to avoid a durable fsync for every small audit/decision write. This materially improves demo latency but permits loss of the most recent transactions after an operating-system or power failure; a production evidence store needs stronger durability and an append-only remote sink.

## Configuration

YAML files under `backend/app/config/` define:

- risk event weights and thresholds;
- contraction policy;
- capability metadata;
- BRΔ factors;
- Immediate Impact factors;
- authorization thresholds and temporary lease duration.

Configuration is loaded once through a process-local cache. It is not re-read per decision. Production evolution requires validation, signing, distribution, version pinning, and safe rollback.

## Management API Boundary

Management mutations are accepted from loopback by default. When `RADIUSLOCK_OPERATOR_TOKEN` is set, callers must provide it in `X-RadiusLock-Operator-Token`; comparison uses `secrets.compare_digest`. This is a publication safeguard for the local lab, not production workload identity. Order Service routes remain demo workload endpoints.

## Trust Boundaries

Trusted in the MVP:

- RadiusLock process and Python runtime;
- policy YAML and active contract administrator;
- Capability Gateway and adapters;
- local host and SQLite integrity.

Untrusted:

- workload requests and operation context;
- safe risk-event callers;
- Order Service request data;
- any resource path outside a trusted adapter.

The primary boundary is the adapter callback: once bypassed, the MVP has no kernel or network control capable of enforcing the decision.
