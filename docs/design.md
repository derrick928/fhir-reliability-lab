# Design decisions

## ADR 001: Probe a user transaction, not just liveness

**Context:** A process can return a successful health response while failing to deliver usable results.
**Decision:** Request a deterministic DocumentReference search for a known synthetic subject. Check HTTP status, JSON, basic resource structure, fixture identity, document metadata and latency.
**Alternatives:** Checking only process liveness is cheap but insufficient; full conformance validation is broader and expensive. This project implements neither a production validator nor full synthetic monitoring infrastructure.
**Tradeoff:** The curated contract detects specific regressions; a real system requires broader profile/terminology validation, separate authorization checks and privacy review.

## ADR 002: Explicit failure reasons; no automatic retry

**Context:** Retries can hide the first failed user experience and increase load on a degraded dependency.
**Decision:** Classify each first attempt and return a nonzero monitor code when the sample misses target. A 429 is classified independently. The demo server can exercise injected faults without external dependencies.
**Tradeoff:** No transient recovery, retry jitter or circuit breaker is implemented. For production, retry idempotent requests within an end-to-end deadline, respect server backoff, meter attempts and original transactions separately.

## ADR 003: Measure the composite SLI

**Decision:** Numerator = successful valid transactions within latency deadline. Denominator = all attempted probes. Use nearest-rank p95 over measured end-to-end durations. Log only allowlisted status/reason/latency fields.
**Tradeoff:** Failures affect both availability and observed latency. Add separated transport, validity and latency SLIs and a time-windowed error budget in real monitoring. The 99% sample target is pedagogical; one violation out of five fails it. The interval option supports regularly spaced samples, and the reported error budget is rounded down to whole attempts, not a time-based production budget.

## ADR 004: Protect the privacy boundary

**Decision:** Local-only, synthetic fixtures, no secrets, no requests to real endpoints, no employer code. No raw body logging. Limit response body to 64 KiB.
**Next:** Threat-model shared infrastructure and run the official FHIR validator against test artifacts before expanding scope. For real operations, require TLS, authorization, auditable identities, secure configuration, and a vetted health-data governance plan.

## Suggested next iteration (Derrick's hands-on work)

1. Add one original failure mode and its tests, such as invalid attachment metadata.
2. Trace each outcome from service response to probe classification to exit code.
3. Explain the differences between socket timeouts, measured transaction latency, and a true end-to-end deadline.
4. Add a structured trend view using multiple synthetic windows; communicate limitations.
5. Document your design changes, test results and lessons in a real commit and LinkedIn post.
