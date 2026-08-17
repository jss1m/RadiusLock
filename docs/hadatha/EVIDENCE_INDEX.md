# RadiusLock Hadatha Evidence Index

| Evidence | File | Description | What it proves |
|---|---|---|---|
| Evidence 01 — RadiusLock Overview | [`README.md`](../../README.md) and live console Overview | Thirty-second problem, idea, stage, boundary, and measured highlights | The submission has a clear cybersecurity problem and a bounded solution |
| Evidence 02 — Verified Service Capability Contract | [`backend/app/services/runtime_service.py`](../../backend/app/services/runtime_service.py), [`tests/test_contract_and_engines.py`](../../tests/test_contract_and_engines.py), and live Contract section | Explicit verified/restricted sets and contract validation | Trust is based on reviewed service function, not an automatically learned baseline |
| Evidence 03 — Authority Before Contraction | [`VALIDATION_RESULTS.md`](VALIDATION_RESULTS.md) and Hadatha Demo Step 1 | Initial Effective Authority and current BR from a real run | The workload begins with a measurable authority set |
| Evidence 04 — Authority After Contraction | [`VALIDATION_RESULTS.md`](VALIDATION_RESULTS.md), [`scenarios.py`](../../backend/app/simulation/scenarios.py), and Hadatha Demo Step 3 | Before/after capability, critical-asset, and BR values | Risk-triggered contraction materially changes enforceable authority |
| Evidence 05 — Service Continuity Test | [`VALIDATION_RESULTS.md`](VALIDATION_RESULTS.md) and [`test_enforcement_and_api.py`](../../tests/test_enforcement_and_api.py) | Health, order read/write, and payment probes after contraction | Verified service functionality remains available in the fixed corpus |
| Evidence 06 — BRΔ Pre-Execution Block | [`VALIDATION_RESULTS.md`](VALIDATION_RESULTS.md), [`capability_gateway.py`](../../backend/app/enforcement/capability_gateway.py), and Hadatha Demo Step 4 | Identity expansion BRΔ, DENY, no acquisition, callback untouched | The dangerous request is controlled before capability acquisition and protected execution |
| Evidence 07 — Immediate Impact Test | [`VALIDATION_RESULTS.md`](VALIDATION_RESULTS.md), [`immediate_impact_engine.py`](../../backend/app/engines/immediate_impact_engine.py), and Hadatha Demo Step 5 | Same existing capability, normal and critical consequence contexts | BRΔ alone is insufficient and Immediate Impact is independently enforced |
| Evidence 08 — Performance Benchmark | [`benchmark.py`](../../benchmark.py), [`VALIDATION_RESULTS.md`](VALIDATION_RESULTS.md), and Validation Lab | Reproducible P50/P95/P99, throughput, CPU, and memory measurements | Inline engine cost is measured in the local in-process boundary |
| Evidence 09 — Automated Test Results | [`tests/`](../../tests/) and [`run_demo.py`](../../run_demo.py) | Automated contract, engine, enforcement, API, security, and release tests | The MVP behavior is executable and regression-tested |
| Evidence 10 — Architecture | [`TECHNICAL_ARCHITECTURE.md`](TECHNICAL_ARCHITECTURE.md), [`ARCHITECTURE.md`](../../ARCHITECTURE.md), and [`THREAT_MODEL.md`](../../THREAT_MODEL.md) | Components, data flow, trust boundaries, and residual risk | The prototype has a defined technical design and honest security boundary |

## Screenshot Evidence

Six key images were captured from the local application without cosmetic editing. The contract and full audit sections remain directly available in the live console for reviewer-controlled capture:

| View | File | Evidence shown |
|---|---|---|
| Overview | [`01-overview.png`](screenshots/01-overview.png) | Problem statement, third path, and live Security State |
| Authority Before | [`03-authority-before.png`](screenshots/03-authority-before.png) | LOW risk, NORMAL state, service available, 9 effective capabilities |
| Authority After | [`04-authority-after.png`](screenshots/04-authority-after.png) | CONTRACTED state and measured 9 → 4 authority change |
| BRΔ Decision | [`05-br-delta-deny.png`](screenshots/05-br-delta-deny.png) | Current/projected BR, +51.9 delta, DENY, no acquisition or protected reach |
| Immediate Impact | [`06-immediate-impact.png`](screenshots/06-immediate-impact.png) | Same capability, BRΔ 0, LOW/ALLOW versus CRITICAL/DENY |
| Validation Lab | [`07-validation-lab.png`](screenshots/07-validation-lab.png) | Four measured PASS gates and Immediate Impact comparison |

The images are supporting evidence snapshots. The executable demo remains the source for a new measurement run.

## Supporting Competition Documents

- [`PROJECT_SUMMARY.md`](PROJECT_SUMMARY.md)
- [`INNOVATION.md`](INNOVATION.md)
- [`VALIDATION_RESULTS.md`](VALIDATION_RESULTS.md)
- [`TECHNICAL_ARCHITECTURE.md`](TECHNICAL_ARCHITECTURE.md)
- [`FEASIBILITY.md`](FEASIBILITY.md)
- [`LIMITATIONS.md`](LIMITATIONS.md)
- [`DEMO_GUIDE.md`](DEMO_GUIDE.md)
