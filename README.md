# RadiusLock

**Adaptive Authority Control for Critical Workloads**

RadiusLock is a defensive runtime-security research prototype. It explores a narrow but useful question: when a workload becomes suspicious, can its authority be reduced toward an explicitly verified service minimum without automatically shutting the service down?

The MVP answers that question in a local simulated environment. It represents authority as explicit capabilities, contracts Effective Authority when risk crosses a configured threshold, and evaluates any later authority expansion before acquisition. A separate Immediate Impact Context prevents BRΔ from overlooking destructive use of a capability the workload already holds.

The implementation is intentionally measurable and modest in its claims. It provides real application-layer enforcement for its protected demo adapters, but it is not yet a kernel, container, Kubernetes, or cloud-IAM enforcement boundary.

## Defense Primitive

> **Risk-triggered authority contraction + consequence-weighted blast-radius authorization for controlled capability re-expansion.**

## Core Concepts

- **Verified Service Capability Contract** — an explicit, versioned list of capabilities reviewed as necessary for the workload. Observed behavior is never promoted automatically to trusted policy.
- **Adaptive Capability Contraction** — reduces Granted Authority to the safe intersection defined by the active contract and contraction policy when risk reaches the configured threshold.
- **BRΔ Engine** — compares current and projected blast-radius scores using asset criticality, privilege, credentials, control-plane reach, trust paths, lateral movement, and recovery access.
- **Immediate Impact Context** — scores volume, destruction, reversibility, sensitivity, availability, and recovery consequences, including operations that require no new capability.
- **Controlled Capability Re-Expansion** — admits approved capabilities only after BRΔ, impact, risk, and contract evaluation. Temporary grants expire fail-closed; reduced-scope grants are one-operation decisions and never add the broad capability to Effective Authority.
- **Pre-Execution Enforcement** — protected callbacks are invoked only after an allowed decision. Denied and approval-required requests never reach the resource adapter.

## Architecture

```mermaid
flowchart TD
    A[Safe Risk Signal] --> B[Risk Engine]
    B --> C[Adaptive Capability Contraction]
    V[Verified Service Capability Contract] --> C
    C --> E[Effective Authority]

    R[Capability or Operation Request] --> D[BRΔ Engine]
    R --> I[Immediate Impact Context]
    E --> H[Authorization Engine]
    V --> H
    B --> H
    D --> H
    I --> H

    H --> G[Pre-Execution Enforcement Gateway]
    G -->|ALLOW / TEMPORARY| P[Protected Adapter]
    G -->|REDUCED SCOPE| S[Scope-Enforcing Adapter]
    G -->|RATE LIMIT| Q[Rate-Limited Adapter]
    G -->|APPROVAL / DENY| X[No Resource Execution]
    P --> Z[(SQLite Demo Resources)]
    S --> Z
    Q --> Z
    H --> T[(Audit and Metrics)]
```

Detailed design and trust boundaries are documented in [ARCHITECTURE.md](ARCHITECTURE.md) and [THREAT_MODEL.md](THREAT_MODEL.md).

## Quick Start

Python 3.10 or newer is required.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

The application reads environment variables from the process; `.env.example` is a safe reference and is not loaded automatically. By default, management mutations are loopback-only. Set `RADIUSLOCK_OPERATOR_TOKEN` in the process environment before intentionally exposing the lab beyond loopback.

Start the API and console:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open:

- Console: `http://127.0.0.1:8000`
- OpenAPI UI: `http://127.0.0.1:8000/docs`
- OpenAPI document: `http://127.0.0.1:8000/openapi.json`

## Demo

Run the complete deterministic validation chain:

```powershell
.\.venv\Scripts\python.exe run_demo.py
```

Add `--json` to print the full evidence record. The command resets only the generated local demo database, uses inert simulated destinations and secrets, and exits nonzero if the four validation gates do not pass.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\ruff.exe check .
```

## Benchmark

```powershell
.\.venv\Scripts\python.exe benchmark.py --iterations 2000
```

The benchmark accepts 10–5000 in-process decisions and reports P50, P95, P99, throughput, process CPU time, and peak traced memory. Results characterize this local code path only; they are not production capacity or end-to-end network measurements.

## Validation

The Validation Lab derives PASS or FAIL from measured evidence for four experiments:

1. **Authority Contraction** — Effective Authority and consequence-weighted blast radius must decrease.
2. **Service Continuity** — health, order read/write, and simulated payment must still succeed while contracted.
3. **Pre-Execution BRΔ Enforcement** — dangerous unrestricted authority must be denied or reduced before acquisition, and denied callbacks must remain untouched.
4. **Enforcement Performance** — authorization percentiles must remain within the documented local lab threshold.

Methodology and the latest audited measurements are in [VALIDATION.md](VALIDATION.md).

## Security Scope

All adverse scenarios are safe simulated security events inside the demo. The project contains no exploit automation, credential theft, malware, persistence, or real lateral-movement implementation. The local Order Service, payment destination, secrets, internal server, administrative API, and backups are inert fixtures or local demo records.

Management mutations are limited to loopback unless an operator token is configured. This is a lab safeguard, not production workload identity or a complete authorization model.

## What RadiusLock Is Not

- Not an EDR replacement.
- Not a SIEM.
- Not a vulnerability scanner.
- Not a malware detection engine.
- Not a production-ready cloud enforcement platform.
- Not evidence that all ransomware, zero-days, credential theft, or lateral movement can be prevented.

## Current MVP Scope

- FastAPI and Pydantic backend with a static HTML/CSS/JavaScript console.
- SQLite persistence created and seeded automatically on first run.
- Explicit contract validation and versioning.
- Configuration-driven risk, contraction, BRΔ, impact, and authorization policy.
- Database, network, secret, administration, and backup demo adapters.
- Audit timeline, metrics, validation scenarios, benchmark, tests, Dockerfile, and GitHub Actions CI.

The repository intentionally has no separate Node/frontend build toolchain.

## Roadmap

1. Linux cgroup/eBPF enforcement with workload identity and signed local policy snapshots.
2. Kubernetes admission and runtime integration.
3. AWS IAM/STS session-policy contraction.
4. Authenticated EDR/XDR risk-signal ingestion.
5. Human approval workflows and production policy distribution.
6. Multi-cloud enforcement adapters.

## Limitations

- Enforcement covers only operations routed through trusted adapters; direct syscall or resource access can bypass this MVP.
- SQLite, the audit log, and the process are not tamper-resistant after host/root compromise.
- Approval-required requests are recorded as pending but no human approval workflow is implemented.
- `RECOVERING` is reserved in the state model; automatic risk reduction and bulk privilege restoration are deliberately not implemented.
- The in-memory rate limiter is per process and not suitable for a distributed deployment.
- Operator-token protection is a local lab safeguard, not workload mTLS, OIDC, or production RBAC.
- Configuration changes are loaded at process start and are not signed or remotely distributed.

## Docker

```powershell
docker build -t radiuslock .
docker run --rm -p 127.0.0.1:8000:8000 radiuslock
```

## License

**LICENSE NOT SELECTED.** The repository owner must choose a license before relying on open-source reuse terms. Common options include MIT, Apache-2.0, or Proprietary / All Rights Reserved.
