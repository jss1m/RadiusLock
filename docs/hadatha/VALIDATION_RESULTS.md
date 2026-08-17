# RadiusLock Validation Results

## Latest Audited Result

| Test | Objective | Method | Measured Result | Status |
|---|---|---|---|---|
| Authority Contraction | Prove Effective Authority decreases | Raise risk using the allow-listed credential-access signal; compare capability, critical-asset, and BR sets before/after | 9 → 4 capabilities; 55.56% authority reduction; critical assets 5 → 0; BR 100.00 → 20.25; 79.75% BR reduction | PASS |
| Service Continuity | Prove verified function remains available after contraction | Execute health, order read, order write, and simulated payment after state becomes `CONTRACTED` | 4/4 succeeded; 0 failed; 100% availability; 0.2431 ms average local in-process latency | PASS |
| Pre-Execution Prevention | Prove material expansion is controlled before acquisition | Request identity administration through a protected callback and lateral reach through a scope-enforcing adapter | 2/2 uncontrolled expansions prevented; 1 denied; 1 reduced; denied requests reached 0 protected resources; 0 false allows | PASS |
| Performance & Reliability | Measure engine latency and fixed-corpus errors | Run 1,000 in-process authorization decisions and evaluate corpus counters | P50 0.0428 ms; P95 0.0489 ms; P99 0.0722 ms; 22,061.08 decisions/s; 0 false contractions; 0 false allows; 0% service disruption | PASS |

## Immediate Impact Validation

Both operations use an already effective `orders_db.write` capability:

| Operation | BRΔ | Impact | Decision | Resource executed |
|---|---:|---|---|---|
| Create one order | 0.0 | LOW | ALLOW | true |
| Safe simulated mass destructive modification | 0.0 | CRITICAL (100.0) | DENY | false |

This test demonstrates that existing authority can create severe consequence without capability expansion and that Immediate Impact Context is an independent authorization input.

## Automated Test Result

The final release audit measured **31 passed, 0 failed, 0 skipped**. The suite is executed directly by `python run_demo.py` and by CI; the demo exits nonzero if it fails.

## Standalone 2,000-Decision Benchmark

- P50: 0.0438 ms
- P95: 0.0491 ms
- P99: 0.0786 ms
- Throughput: 21,852.72 decisions/s
- Process CPU time: 78.12 ms
- Peak traced memory: 75.80 KiB

## Test Environment

- Date: 2026-08-17
- Operating system: Windows build reported by Python as `Windows-10-10.0.26200-SP0`
- Processor visibility: `Intel64 Family 6 Model 140 Stepping 1, GenuineIntel`; 8 logical processors exposed to the process
- Python: 3.10.9
- Runtime: local CPython virtual environment
- Storage: local SQLite using WAL and `synchronous=NORMAL`
- Benchmark: one process, one host, in-process engine calls; no network hop

## Reproduction

```powershell
.\.venv\Scripts\python.exe run_demo.py
.\.venv\Scripts\python.exe benchmark.py --iterations 2000
.\.venv\Scripts\python.exe -m pytest
```

## Limitations

- Results characterize one deterministic safe corpus, not real-world attack coverage.
- Availability is the success ratio of four legitimate probes, not an uptime SLA.
- False-contraction and false-allow values apply only to the fixed tested scenarios.
- Performance is in-process and machine-specific; it is not a production capacity or distributed latency measurement.
- Adverse resources and risk signals are simulated.
