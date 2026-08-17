# RadiusLock Validation

## Evidence Principle

Every PASS/FAIL result and numeric value in the Validation Lab is derived from an executable safe scenario. The interface reads the latest persisted validation payload from `GET /api/validation`; it does not contain decorative metric constants.

Static results below are a dated audit snapshot. Timing can vary on later runs and should be reported with its environment.

## Deterministic Method

`python run_demo.py` resets the generated local database and performs this chain:

1. Start the Order Service with initial Granted and Effective Authority.
2. Execute normal order write/read and simulated payment operations.
3. Inject the allow-listed `credential_access_attempt` event.
4. Cross the configured risk threshold and apply Adaptive Capability Contraction.
5. Measure capability count, critical reachable assets, and BR before and after.
6. Test health, order read/write, and payment while `CONTRACTED`.
7. Route an `identity.admin.assume` request through the Capability Gateway and prove the denied protected callback is untouched.
8. Request lateral access and prove the reduced scope does not persist unrestricted authority.
9. Compare one normal order write with a safe 500,000-record destructive context using the same existing capability.
10. Run a 1,000-decision in-process authorization benchmark.
11. Derive validation PASS/FAIL.
12. Run the complete automated pytest suite; the command exits nonzero on any validation or test failure.

All resources are inert local fixtures or SQLite records. No exploit, external target, real credential, real lateral movement, or destructive system command is used.

## Test 1 — Authority Contraction

Pass criteria:

- Effective capability count decreases.
- Consequence-weighted BR decreases.
- Non-contract capabilities are absent from Effective Authority.
- Administrative authority is executable before contraction in the lab and cannot invoke its protected callback after contraction.

Measured fields:

- capabilities before and after;
- authority reduction percentage;
- critical reachable assets before and after;
- BR before and after;
- BR reduction percentage; and
- removed capability list.

## Test 2 — Service Continuity

Pass criteria:

- health, order read, order write, and simulated payment all succeed after contraction;
- the fixed-corpus availability is 100%.

This is a functional continuity check, not an uptime SLA.

## Test 3 — Pre-Execution BRΔ Enforcement

Pass criteria:

- `identity.admin.assume` is denied and does not enter Effective Authority;
- the identity protected callback is not invoked;
- reduced lateral scope does not persist unrestricted authority;
- all dangerous expansion requests are controlled before unrestricted acquisition; and
- false allows remain zero in the fixed corpus.

## Test 4 — Performance & Reliability

Pass criteria:

- the 1,000-decision in-process benchmark completes;
- P99 engine decision latency is below the documented 10 ms local-lab threshold;
- false contractions and false allows remain zero; and
- no fixed-corpus legitimate service probe is disrupted.

## Immediate Impact Validation

The validation proves BRΔ is not the only authorization input:

| Same existing capability | Operation | Expected evidence |
|---|---|---|
| `orders_db.write` | Create one order | BRΔ 0; LOW impact; ALLOW; write executes |
| `orders_db.write` | Safe simulated mass destructive modification | BRΔ 0; CRITICAL impact; DENY; protected callback does not execute |

## Latest Audited Results

Measured on 2026-08-17 using Python 3.10.9 on the local Windows audit host. Performance values are machine-specific.

```text
[PASS] Authority Contraction
Capabilities: 9 → 4
Authority reduction: 55.56%
Critical reachable assets: 5 → 0
Blast radius: 100.00 → 20.25
Blast-radius reduction: 79.75%
Removed administrative authority executed after contraction: false

[PASS] Service Continuity
Successful legitimate requests: 4/4
Failed: 0
Availability: 100.0%
Average local in-process service latency: 0.2431 ms

[PASS] Pre-Execution BRΔ Enforcement
Dangerous requests: 2
Uncontrolled expansions prevented: 2
identity.admin.assume current BR: 20.25
identity.admin.assume projected BR: 72.15
identity.admin.assume BRΔ: +51.9
identity.admin.assume decision: DENY
Capability acquired: false
Protected resources reached by denied requests: 0
False allows: 0

[PASS] Immediate Impact Context
Normal order write: BRΔ 0.0 / LOW / ALLOW / executed true
Mass simulated modification: BRΔ 0.0 / CRITICAL 100.0 / DENY / executed false

[PASS] Enforcement Performance — 1,000 decisions
P50: 0.0428 ms
P95: 0.0489 ms
P99: 0.0722 ms
Throughput: 22,061.08 decisions/s
Peak traced memory: 37.24 KiB
Estimated process CPU overhead: 46.875 ms
False contractions: 0
False allows: 0
Service disruption rate: 0.0%
```

Automated tests: 31 passed, 0 failed, 0 skipped.

Standalone 2,000-decision benchmark: P50 0.0438 ms, P95 0.0491 ms, P99 0.0786 ms, 21,852.72 decisions/s, 78.12 ms process CPU time, and 75.80 KiB peak traced memory.

## Test Environment

- OS reported by Python: `Windows-10-10.0.26200-SP0`
- Processor identifier exposed to the process: `Intel64 Family 6 Model 140 Stepping 1, GenuineIntel`
- Logical processors exposed: 8
- Python: 3.10.9
- Persistence: local SQLite, WAL, `synchronous=NORMAL`
- Measurement: single-process, local, in-process; no network hop

## Reproduce

```powershell
.\.venv\Scripts\python.exe run_demo.py
.\.venv\Scripts\python.exe benchmark.py --iterations 2000
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\ruff.exe check .
```

The full runtime evidence is persisted in the ignored `radiuslock.db` and exposed by `GET /api/validation` while the local lab is running.

## Interpretation Limits

- Results do not represent production attack-prevention effectiveness.
- The fixed test corpus does not establish general false-positive or false-negative rates.
- Local in-process performance does not establish production throughput, distributed latency, or scalability.
- Safe simulations do not validate kernel, Kubernetes, cloud-IAM, or EDR/XDR enforcement.
