# RadiusLock Validation

## Method

`python run_demo.py` resets the generated local database and performs one deterministic safe chain:

1. Start the Order Service with its initial Granted and Effective Authority.
2. Execute a normal order write/read and simulated payment.
3. Inject an allow-listed `credential_access_attempt` signal.
4. Cross the configured risk threshold and apply Adaptive Capability Contraction.
5. Measure capability count, critical reachable assets, and BR score before and after.
6. Test workload health, order read/write, and payment while contracted.
7. Request `identity.admin.assume`; calculate projected BRΔ and deny before acquisition.
8. Request lateral reach with a reduced scope; confirm broad authority is not persisted.
9. Attempt a 500,000-record destructive context using existing `orders_db.write`; deny before the protected callback.
10. Execute the in-process authorization benchmark and derive the four PASS/FAIL gates.

All resources are local simulated fixtures. No exploit, external target, real secret, or destructive system command is used.

## 1. Authority Contraction

Pass criteria:

- Effective capability count decreases.
- Consequence-weighted BR score decreases.
- Non-contract capabilities are absent from Effective Authority.
- An enforcement probe for removed administrative authority cannot invoke its callback.

## 2. Service Continuity

Pass criteria:

- Health, order read, order write, and simulated payment all succeed while `CONTRACTED`.
- Availability for those legitimate probes is 100%.

## 3. Pre-Execution BRΔ Prevention

Pass criteria:

- `identity.admin.assume` is denied and never enters Effective Authority.
- Reduced lateral scope does not persist the broad capability.
- Denied protected callbacks remain untouched.
- The critical existing-authority operation leaves protected state unchanged.

## 4. Enforcement Performance

Pass criteria:

- The deterministic in-process benchmark completes.
- P99 engine decision latency remains below the lab threshold of 10 ms.
- False contraction, false allow, and measured service disruption counts remain zero in this fixed corpus.

## Latest Audited Results

Measured on 2026-08-17 in a newly created Python 3.10 virtual environment on the local Windows audit host. Results are machine-specific and do not represent production capacity.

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
Availability: 100.0%
Error rate: 0.0%
Average local in-process service latency: 0.4614 ms

[PASS] Pre-Execution BRΔ Enforcement
Dangerous requests: 2
Uncontrolled expansions prevented: 2
identity.admin.assume BRΔ: +51.9
identity.admin.assume decision: DENY
Blocked before acquisition: 1
Reduced before unrestricted acquisition: 1
Protected destructive callback executed: false
False allows: 0

[PASS] Enforcement Performance — 1,000-decision validation run
P50: 0.0665 ms
P95: 0.1260 ms
P99: 0.1784 ms
Throughput: 12,601.17 decisions/s
Peak traced memory: 37.29 KiB
Approximate process CPU time above an unmeasurably small empty-loop baseline: 78.125 ms
False contractions: 0
Service disruption rate: 0.0%

Standalone 2,000-decision benchmark
P50: 0.0676 ms
P95: 0.1279 ms
P99: 0.1767 ms
Throughput: 11,584.34 decisions/s
Process CPU time: 171.88 ms
Peak traced memory: 75.80 KiB
```

The full machine-readable evidence is persisted locally in the ignored `radiuslock.db` and exposed by `GET /api/validation` while the lab is running.
