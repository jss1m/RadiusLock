# RadiusLock Limitations and Claim Boundaries

## Implemented Boundary

RadiusLock is a **Functional Defensive MVP / Research Prototype**. It performs real policy evaluation, state contraction, decision persistence, and callback gating for the protected operations routed through its local application adapters.

## Simulated Elements

- security risk signals;
- Order Service dependencies and payment destination;
- identity, secrets, internal server, administration, and backup resources;
- dangerous expansion attempts; and
- mass destructive operation context.

No real target or destructive host operation is involved.

## Not Implemented

- eBPF, Linux Security Modules, cgroup, syscall, or container enforcement;
- Kubernetes enforcement;
- AWS IAM/STS or other cloud-IAM integration;
- EDR/XDR ingestion;
- production workload identity, OIDC, mTLS, or RBAC;
- distributed policy, multi-node consistency, or high availability;
- human approval workflow completion;
- tamper-resistant evidence storage;
- production recovery and rollback; or
- enterprise pilot.

## Measurement Limits

- The four service probes are a fixed functional corpus, not an uptime study.
- False contractions and false allows are counts in that corpus only.
- Benchmark results are local in-process engine timings, not network or production latency.
- One local machine and Python runtime do not establish scalability.
- Safe simulations do not establish prevention effectiveness against real incident populations.

## Claims That Are Supported

- The implemented lab contracted Effective Authority from 9 to 4 capabilities in the audited scenario.
- The four verified service probes succeeded after contraction.
- The identity-administration request was denied before acquisition and its protected callback was not invoked.
- A critical simulated mass operation using existing authority was denied before the protected callback.
- The repository contains an executable MVP, tests, benchmark, evidence, and guided demo.

## Claims That Are Not Supported

- production-ready or enterprise-ready;
- prevents all ransomware, zero-days, credential theft, or lateral movement;
- guarantees uptime, containment, or security;
- replaces EDR/XDR, SIEM, IAM, WAF, CNAPP, antivirus, or isolation;
- validated on Linux kernel, Kubernetes, or cloud enforcement;
- proven financial savings or incident reduction;
- independently proven global originality;
- deployed with an Omani government, bank, telecommunications operator, or enterprise customer; or
- commercially validated.
