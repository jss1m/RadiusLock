# RadiusLock Technical Architecture

## Security Objective

Reduce the authority available to a suspicious workload toward an explicitly verified service minimum, then evaluate material capability re-expansion before acquisition using BRΔ and Immediate Impact Context.

## Component Map

| Component | Implemented responsibility |
|---|---|
| Capability model and catalog | Describes resource, action, criticality, privilege, reversibility, BR weight, impact weight, and scope behavior |
| Verified Service Capability Contract | Stores explicit verified and restricted capability sets as versioned records |
| Risk Engine | Maps allow-listed safe events to bounded risk and state |
| Contraction Engine | Calculates the safe Effective Authority intersection at the configured threshold |
| BRΔ Engine | Computes current BR, projected BR, delta, level, and explanatory factors |
| Immediate Impact Engine | Evaluates consequence from volume, rate, destruction, reversibility, sensitivity, availability, controls, and recovery |
| Authorization Engine | Produces ALLOW, TEMPORARY, REDUCED_SCOPE, RATE_LIMIT, REQUIRE_APPROVAL, or DENY |
| Runtime Service | Orchestrates state, expiry, persistence, evaluation, audit, metrics, and benchmark |
| Capability Gateway | Evaluates before invoking a protected callback |
| Protected adapters | Demonstrate database, network, secret, administration, backup, scope, and rate enforcement |
| Validation Lab | Executes the deterministic safe evidence chain and derives PASS/FAIL |
| FastAPI and console | Expose local APIs, guided Hadatha Demo, Validation Lab, metrics, and audit timeline |

## Runtime Flow

```text
Safe risk event
  → Risk Engine
  → state/risk update
  → threshold check
  → Adaptive Capability Contraction
  → persist removed Effective Authority

Capability or operation request
  → load workload + active contract + active leases
  → calculate Current BR / Projected BR / BRΔ
  → calculate Immediate Impact
  → authorization decision
  → persist decision and audit
  → gateway invokes adapter only for enforceable result
```

## Pre-Execution Boundary

`CapabilityGateway.enforce` evaluates the request before its callback. `DENY` and `REQUIRE_APPROVAL` never invoke the callback. A reduced-scope outcome does not persist unrestricted authority; the trusted adapter must enforce the returned scope. Expired temporary leases are pruned before capability-state reads.

## Data and Evidence

SQLite stores workload state, capability metadata, immutable contract versions, grants, leases, pending approvals, authorization decisions, audit events, demo orders, service counters, and validation results.

The database is a generated local artifact and excluded from Git. It is not a tamper-resistant ledger.

## Trust Boundaries

Trusted in the MVP:

- RadiusLock process, policy, gateway, and adapters;
- local Python runtime and host;
- contract administrator; and
- SQLite integrity.

Untrusted:

- caller-provided operation context;
- simulated risk-event input;
- workload request data; and
- any resource path outside the trusted adapters.

The dominant residual risk is adapter bypass. A production boundary needs enforcement below or outside the workload.

## Technology

- Python 3.10+
- FastAPI and Pydantic
- PyYAML configuration
- SQLite
- Static HTML, CSS, and JavaScript
- pytest, Ruff, Bandit, pip-audit, Dockerfile, and GitHub Actions
