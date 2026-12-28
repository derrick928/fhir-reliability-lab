# Synthetic transaction incident runbook

## Trigger and first response
- Monitor misses target or emits a data-integrity failure. Confirm scenario and time window; this is a local training lab.
- Check `/health` separately; process liveness does not imply correct search results.
- Stop repeated retries during 429/503 or timeout. Identify the specific failure reason in the structured event.
- A subject mismatch or duplicate document ID in a real clinical workflow would require restricting affected delivery, preserving safe evidence, and escalating to the security/data-integrity and clinical owners under the organization's incident policy. Never include protected health information in an incident channel.

| Outcome | Triage direction | Recovery evidence |
|---|---|---|
| http_503, transport_error | Service availability; dependency or release status | Repeat controlled healthy transaction |
| http_429 | Rate limit; capacity/backoff | Stable successful probes within limits |
| timeout, slow_transaction | End-to-end latency, capacity, dependency duration | Healthy latency across a meaningful window |
| invalid_json, invalid_bundle, invalid_document | Response contract, recent changes | Contract checks pass on reviewed fixtures |
| subject_mismatch, duplicate_id | Data-integrity boundary, mapping, identity/uniqueness rules | Correct fixture, no duplicates; approved response |
| fixture_missing | Fixture lifecycle and search routing | Expected synthetic result returns |

## Recovery exercise
Run `python -m fhir_lab demo` to reproduce all faults, then run a standalone healthy service and monitor. Capture only the structured output and explain the remediation. In a real system, define owners, escalation thresholds, change controls, a rollback plan, privacy guardrails, and recovery validation before incident closeout.

## Postmortem template

- Impact (scope and user outcomes; no sensitive records)
- Timeline (detection, escalation, mitigation and recovery)
- Trigger and contributing factors
- What prevented or delayed detection
- Corrective actions, owner, due date and verification
