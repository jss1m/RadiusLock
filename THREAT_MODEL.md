# RadiusLock Threat Model

## Assume Breach Model

RadiusLock assumes an application workload may be compromised, coerced, or behaving suspiciously while the host and RadiusLock enforcement process remain trustworthy. The objective is to reduce the workload's usable authority and reject dangerous authority expansion or immediate consequences before an instrumented protected operation executes.

It does not assume that historical behavior is legitimate. Trust originates from the explicit, versioned Verified Service Capability Contract.

## Protected Assets

- Order data integrity and Order Service availability.
- Payment destination access.
- Administrative roles, APIs, and simulated secrets.
- Internal destinations and trust paths.
- Backup and recovery infrastructure.
- Contract, policy, Effective Authority, authorization decisions, and audit evidence.

## Attacker Capabilities

The modeled attacker can influence workload requests, request capabilities beyond the verified purpose, and attempt high-volume or destructive operations using legitimate write authority. Risk signals are simulated defensive inputs and are not treated as proof of attribution or compromise.

The model does not include an attacker with root access to the host, write access to policy/SQLite, or code execution inside the RadiusLock process.

## Trusted Components

- RadiusLock process, engines, Capability Gateway, and adapters.
- Reviewed capability catalog, policy configuration, and contract administrator.
- Local operating system, Python runtime, and SQLite file integrity.
- Scope enforcement implemented inside a trusted adapter.

## Untrusted Components

- Workload, API request bodies, and operation context.
- Management callers until loopback/operator-token checks pass.
- Risk signals and business justification text.
- Any direct resource-access path not mediated by an adapter.

## Trust Boundaries

1. HTTP caller → FastAPI validation and management guard.
2. Workload request → Runtime authorization engines.
3. Authorization result → Capability Gateway.
4. Gateway → protected adapter callback.
5. Runtime → local SQLite evidence store.

## Covered Threats

- Retention of unnecessary application-level authority after risk elevation.
- Unverified capability acquisition without policy evaluation.
- High-BRΔ administrative, credential, control-plane, lateral, or recovery expansion.
- Destructive use of an already verified write capability when Immediate Impact is critical.
- Broad capability persistence after a reduced-scope one-operation authorization.
- Use of an expired temporary lease.
- Accidental remote invocation of management mutations when no operator token is configured.

## Not Covered

- Syscalls, database connections, network access, or cloud APIs that bypass adapters.
- Kernel, container, Kubernetes, service-mesh, or cloud-IAM enforcement.
- Host/root compromise, policy tampering, audit tampering, rollback, or SQLite theft.
- Exploit, malware, credential-theft, persistence, ransomware, or zero-day detection.
- Distributed rate limiting, high availability, multi-node consistency, or failover.
- Production OIDC/mTLS workload identity, RBAC, approval workflow, or secret management.
- Authenticity and quality of external EDR/XDR signals.

## Residual Risks and MVP Limitations

The dominant residual risk is bypass: a compromised workload with a direct uninstrumented resource path is outside this MVP's boundary. The operator token is a shared lab safeguard and must not be treated as production authentication. SQLite evidence is mutable by a host administrator. A malicious or mistaken contract administrator can verify excessive authority. Configuration is unsigned and process-local.

The next security boundary must therefore be below the application: cgroup/eBPF hooks or a proxy/identity layer that the workload cannot bypass, paired with signed policy and workload identity.
