# RadiusLock

> **RadiusLock is a defensive runtime security prototype that contracts workload authority when risk rises, preserves verified service capabilities, and evaluates capability re-expansion before execution using projected blast-radius growth and immediate consequence context.**

**Technical core:** BRΔ Engine + Adaptive Capability Contraction

**Defense primitive:** Risk-triggered authority contraction + consequence-weighted blast-radius authorization for controlled capability re-expansion

**Current stage:** Functional Defensive MVP / Research Prototype

| What a reviewer needs | Evidence |
|---|---|
| Is there a working MVP? | FastAPI runtime, policy engines, enforcement gateway, protected adapters, SQLite evidence, web console, tests, benchmark, and deterministic demo |
| What is technically different? | Explicit verified function + risk-triggered contraction + pre-execution BRΔ + Immediate Impact Context |
| What was measured? | 9 → 4 effective capabilities, 55.56% authority reduction, 100% fixed-corpus service continuity, denied identity expansion with 0 protected resources reached |
| Where is the competition evidence? | [`docs/hadatha/`](docs/hadatha/) and [`VALIDATION.md`](VALIDATION.md) |
| What is the boundary? | Application-layer enforcement for operations routed through trusted demo adapters; not kernel, Kubernetes, or cloud-IAM enforcement |

![RadiusLock competition console](docs/hadatha/screenshots/01-overview.png)

## The Problem

Security tools can detect suspicion and responders can isolate a server. The difficult middle ground is what happens to the authority of a workload that must continue providing a business service:

```text
Leave Server Running
→ availability remains, but a suspicious workload may retain excessive authority.

Isolate Server Completely
→ containment increases, but the business service may stop.
```

Initial compromise becomes materially more dangerous when the affected workload can retain broad privileges or acquire access to administration, identity, secrets, internal systems, control planes, or recovery infrastructure.

## The Idea

RadiusLock explores a third response path:

```text
Risk rises
    ↓
Authority contracts
    ↓
Verified service capabilities remain
    ↓
Dangerous capabilities are removed
    ↓
Re-expansion requires BRΔ-aware pre-execution authorization
```

The research hypothesis is not that RadiusLock replaces detection or isolation. It is that suspicious workloads can have their authority contracted toward an explicitly reviewed service contract while material re-expansion is evaluated before acquisition.

## Defense Primitive

> **Risk-triggered authority contraction + consequence-weighted blast-radius authorization for controlled capability re-expansion.**

RadiusLock is a proposed **Runtime Authority Resilience Layer**. It is complementary to EDR/XDR, SIEM, workload isolation, IAM, and platform security controls.

## How RadiusLock Works

1. An administrator defines a versioned **Verified Service Capability Contract**.
2. The workload begins with a measurable Granted and Effective Authority set.
3. A safe allow-listed runtime risk signal raises the workload risk score.
4. At the configured threshold, **Adaptive Capability Contraction** reduces Effective Authority toward the verified contract.
5. Every later capability request is evaluated before acquisition by the **BRΔ Engine** and **Immediate Impact Engine**.
6. The enforcement gateway invokes a protected adapter only for an enforceable outcome.
7. Decisions, contractions, capability removal, validation evidence, and service measurements are recorded locally.

## Architecture

```mermaid
flowchart TD
    S[Safe Risk Signal] --> R[Risk Engine]
    V[Verified Service Capability Contract] --> C[Adaptive Capability Contraction]
    R --> C
    C --> E[Effective Authority]
    Q[Capability or Operation Request] --> B[BRDelta Engine]
    Q --> I[Immediate Impact Engine]
    E --> A[Authorization Engine]
    V --> A
    R --> A
    B --> A
    I --> A
    A --> G[Pre-Execution Enforcement Gateway]
    G -->|Enforceable decision| P[Protected Adapter]
    G -->|Deny or approval required| X[No protected execution]
    P --> D[(Safe local demo resources)]
    A --> L[(Audit and validation evidence)]
```

Detailed component design and trust boundaries are in [`ARCHITECTURE.md`](ARCHITECTURE.md), [`THREAT_MODEL.md`](THREAT_MODEL.md), and [`docs/hadatha/TECHNICAL_ARCHITECTURE.md`](docs/hadatha/TECHNICAL_ARCHITECTURE.md).

## Verified Service Capability Contract

The contract is explicit and reviewed. Observed behavior is not automatically promoted into trusted policy.

| Verified for Order Service | Not required / restricted by default |
|---|---|
| `orders_db.read` | `admin_api.connect` |
| `orders_db.write` | `identity.admin.assume` |
| `payment_api.connect` | `secret.admin.read` |
| `logs.write` | `backup.delete` |
|  | `internal_server.connect` |

The API validates unknown capabilities, overlap, duplicates, and empty verified sets before creating a new immutable contract version.

## Adaptive Capability Contraction

The configured risk transition is:

```text
NORMAL → SUSPICIOUS → CONTRACTED
```

The latest audited local run measured:

- Effective capabilities: **9 → 4**
- Removed capabilities: **5**
- Authority reduction: **55.56%**
- Critical reachable assets: **5 → 0**
- Consequence-weighted blast radius: **100.00 → 20.25**
- Blast-radius reduction: **79.75%**

These values are derived by `SimulationLab`; they are not presentation constants.

## BRΔ Engine

Before a capability is acquired, the engine calculates:

```text
Current Blast Radius
Projected Blast Radius
BRΔ = Projected − Current
```

The score considers asset criticality, privilege, credential access, control-plane reach, trust paths, lateral movement, and recovery infrastructure. The result includes reasons explaining the projected increase.

In the latest audited identity-administration scenario:

- Capability: `identity.admin.assume`
- Current BR: **20.25**
- Projected BR: **72.15**
- BRΔ: **+51.9**
- Decision: **DENY**
- Capability acquired: **false**
- Protected resource reached: **false**

## Immediate Impact Context

BRΔ alone is insufficient because existing authority can be dangerous even when no expansion occurs. The validation uses `orders_db.write` for both cases:

| Operation | BRΔ | Measured impact | Decision | Protected operation executed |
|---|---:|---|---|---|
| Create one order | 0.0 | LOW | ALLOW | true |
| Safe simulated mass destructive modification | 0.0 | CRITICAL (100.0) | DENY | false |

This demonstrates the need to combine authority-expansion risk with immediate consequence context.

## Validation

The four validation gates execute real code paths in the safe local lab:

| Test | Latest result | Measured evidence |
|---|---|---|
| Authority Contraction | PASS | 9 → 4 capabilities; 55.56% authority reduction; 79.75% BR reduction |
| Service Continuity | PASS | 4/4 legitimate probes; 100% availability in the fixed corpus |
| Pre-Execution BRΔ Enforcement | PASS | 2/2 uncontrolled expansions prevented; denied requests reached 0 protected resources |
| Performance & Reliability | PASS | P50 0.0428 ms; P95 0.0489 ms; P99 0.0722 ms; 0 false contractions; 0 false allows |

Performance values are an in-process measurement on the documented local Windows host, not an end-to-end production capacity claim. Full methodology and environment details are in [`VALIDATION.md`](VALIDATION.md) and [`docs/hadatha/VALIDATION_RESULTS.md`](docs/hadatha/VALIDATION_RESULTS.md).

## Innovation

The proposed innovation is the enforced sequence of four elements:

1. **Verified Service Capability Contract**
2. **Risk-Triggered Authority Contraction**
3. **BRΔ Pre-Execution Authorization**
4. **Immediate Impact Context**

```text
Verified Function
      +
Runtime Risk
      +
Authority Contraction
      +
Projected BRΔ
      +
Immediate Consequence
      ↓
Pre-Execution Authorization
```

### Technical Differentiation

RadiusLock does not attempt to replace EDR/XDR or traditional workload isolation. Its research hypothesis is that suspicious workloads can have authority contracted toward an explicitly verified service capability contract, while material re-expansion is subject to consequence-weighted blast-radius authorization before acquisition.

No claim is made that this is the first or only implementation of authority reduction or blast-radius analysis.

## Demo

Run the complete evidence-producing scenario:

```powershell
.\.venv\Scripts\python.exe run_demo.py
```

The command performs:

```text
Healthy Service
→ Risk Trigger
→ Authority Contraction
→ Service Still Available
→ Dangerous Capability Request
→ Projected BRΔ
→ Pre-Execution DENY
→ Existing Authority Abuse
→ Immediate Impact DENY
→ Validation Summary
→ Automated Tests
```

It exits nonzero if the validation or automated test suite fails. Add `--json` to include the in-memory machine-readable result. The web console also provides a guided **Hadatha Demo** and the full **Validation Lab**.

## Current MVP Scope

- FastAPI/Pydantic runtime and static responsive web console.
- Explicit versioned capability contract.
- Configuration-driven risk, contraction, BRΔ, impact, and authorization engines.
- Application-layer Capability Gateway and database, network, secret, administration, and backup adapters.
- Pre-execution denial, approval-required, temporary, reduced-scope, and rate-limited outcomes.
- Temporary grant expiry and fail-closed state reads.
- SQLite audit, decision, service, and validation evidence.
- Deterministic scenario runner, benchmark, automated tests, Dockerfile, and CI.
- Safe simulated resources and security events only.

## Potential Impact

RadiusLock is designed to potentially help organizations reduce:

- blast radius of compromised workloads;
- unnecessary service shutdown during containment;
- lateral expansion risk;
- incident recovery complexity; and
- excessive runtime authority.

Potential target environments include banking, telecommunications, government digital services, cloud service providers, critical digital infrastructure, and large enterprises using Linux, Kubernetes, or cloud workloads.

No financial savings, incident-reduction percentage, or uptime guarantee has been established.

### Relevance to Oman

RadiusLock is intended as a locally developed defensive cybersecurity innovation that could be further developed for organizations operating critical digital services in Oman, including government, telecommunications, banking and cloud-dependent environments.

The project can contribute to local cybersecurity product engineering, technical capability development, and exploration of security research that may later become a commercial product. No government, bank, or telecommunications pilot is claimed.

## Relevance to Cybersecurity Industry

The project examines a practical containment tradeoff: reducing compromised-workload authority without automatically removing the verified function the organization still needs. It can complement detection, identity, workload protection, and incident-response systems by consuming trusted risk signals and applying authority-oriented controls closer to execution.

## Target Users

RadiusLock is a prospective B2B/B2G security product, not a consumer application.

Primary buyers and operators could include CISOs, Security Operations, Cloud Security, Platform Security, Infrastructure Security, and DevSecOps teams in:

- banks and telecommunications operators;
- government entities;
- cloud and SaaS providers;
- critical-infrastructure organizations; and
- large enterprises.

## Productization Roadmap

| Phase | Scope |
|---|---|
| MVP — implemented | Safe simulated enforcement, verified contract, adaptive contraction, BRΔ, Immediate Impact, validation |
| Phase 2 — research | Linux enforcement using eBPF/LSM and strong workload identity |
| Phase 3 — future | Kubernetes policy and runtime enforcement |
| Phase 4 — future | AWS IAM/STS integration and authenticated EDR/XDR risk-signal ingestion |
| Phase 5 — future | Controlled enterprise pilot |

### Proposed Commercial Model

A future **Enterprise Subscription** could be priced by protected workloads, servers, clusters, or cloud accounts. An Enterprise Integration Tier could cover EDR/XDR, IAM, Kubernetes, and cloud integrations.

This commercial model is proposed and has not been market-validated.

## Limitations

- Enforcement covers only operations routed through trusted adapters; direct resource or syscall paths can bypass this MVP.
- There is no eBPF, LSM, Kubernetes, AWS IAM/STS, or EDR/XDR integration.
- The risk events and adverse operations are safe simulations, not production telemetry.
- SQLite and local audit evidence are mutable after host/root compromise and are not a tamper-resistant ledger.
- The operator token is a lab safeguard, not production OIDC, mTLS, RBAC, or workload identity.
- The approval outcome creates a pending record but no human approval workflow is implemented.
- Configuration is process-local, unsigned, and not distributed.
- The benchmark is in-process and single-host; it is not an enterprise scalability test.
- False-contraction, false-allow, and service-disruption counts apply only to the fixed validation corpus.

See [`docs/hadatha/LIMITATIONS.md`](docs/hadatha/LIMITATIONS.md) and [`docs/hadatha/FEASIBILITY.md`](docs/hadatha/FEASIBILITY.md).

## Security & Ethical Scope

All adverse scenarios are safe simulated security scenarios. The repository contains no exploit code, malware, credential stealing, persistence, real lateral movement, destructive host commands, or attack automation against external systems.

The Order Service, payment destination, secrets, internal server, administrative API, identity role, and backups are inert fixtures or local records. RadiusLock is not an EDR, SIEM, vulnerability scanner, antivirus, ransomware detector, WAF, or CNAPP replacement.

## Installation

Python 3.10 or newer is required.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

Environment options are documented in `.env.example`. The project does not automatically load a `.env` file. Management mutations are loopback-only unless `RADIUSLOCK_OPERATOR_TOKEN` is configured.

## Run

Start the local API and console:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open:

- Console: `http://127.0.0.1:8000`
- API reference: `http://127.0.0.1:8000/docs`
- OpenAPI document: `http://127.0.0.1:8000/openapi.json`

Run the standalone benchmark:

```powershell
.\.venv\Scripts\python.exe benchmark.py --iterations 2000
```

Docker packaging is also provided:

```powershell
docker build -t radiuslock .
docker run --rm -p 127.0.0.1:8000:8000 radiuslock
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\ruff.exe check .
```

The security and enforcement tests cover contract validation, risk thresholds, contraction, adapter fail-closed behavior, temporary expiry, reduced scope, rate limiting, BRΔ differentiation, management guards, input bounds, API continuity, Hadatha console delivery, and the full validation chain.

## License

**LICENSE NOT SELECTED.** The repository owner must choose licensing terms before relying on open-source reuse rights. Until then, no open-source license grant should be inferred.
