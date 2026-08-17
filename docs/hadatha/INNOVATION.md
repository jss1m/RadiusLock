# RadiusLock Innovation

## Research Hypothesis

RadiusLock tests whether a suspicious workload can have authority contracted toward an explicitly verified service capability contract while preserving that service function, and whether material re-expansion can be controlled before capability acquisition using consequence-weighted blast-radius growth.

## The Four-Part Primitive

### 1. Verified Service Capability Contract

The service minimum is explicit, versioned, and validated. Observed runtime behavior is not automatically treated as trusted truth.

### 2. Risk-Triggered Authority Contraction

When configured runtime risk crosses the contraction threshold, Effective Authority is recalculated from Granted Authority, the active verified contract, and contraction policy. Removed capabilities are persisted and audited.

### 3. BRΔ Pre-Execution Authorization

The system calculates current and projected consequence-weighted blast radius before a requested capability is acquired. The decision record includes BRΔ and the factors that explain it.

### 4. Immediate Impact Context

The same capability can support a low-impact legitimate operation and a critical-impact mass operation. RadiusLock therefore evaluates volume, rate, destruction, reversibility, sensitivity, availability, security-control, and recovery consequences even when BRΔ is zero.

## Combined Sequence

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

The dashboard is an evidence surface for this sequence; it is not the claimed innovation.

## Technical Differentiation

Traditional detection commonly follows an attack-to-detection-to-investigation-to-response sequence. RadiusLock evaluates a complementary risk-to-contraction-to-BRΔ-to-pre-execution-control sequence.

Full isolation may increase containment while reducing availability. No isolation may preserve availability while leaving broad authority. RadiusLock investigates whether verified function can be preserved while nonessential authority is contracted.

No claim is made that RadiusLock is the first such concept, has no competitors, or is globally unique. Independent prior-art and market research remain future work.

## Original Work Demonstrated in the Repository

- configuration-driven risk, contraction, BRΔ, impact, and authorization engines;
- explicit capability and contract domain models;
- pre-execution enforcement gateway and protected adapters;
- temporary expiry, reduced-scope, rate-limit, approval-required, and denial behavior;
- deterministic validation scenarios and evidence persistence; and
- a guided competition-mode interface backed by the running API.
