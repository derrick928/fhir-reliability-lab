# FHIR reliability lab

A small Python lab for monitoring a document lookup. The question behind it: what if a FHIR endpoint returns HTTP 200, but the result is still wrong?

A local service returns a synthetic R4 DocumentReference search response. A separate monitor checks the transaction and records why it failed. The service can inject faults so the monitor is tested against known outcomes, rather than only testing the happy path.

## Run it

Python 3.11 or later. No external dependencies.

```sh
python -m unittest discover -s tests -v
python -m fhir_lab demo
```

To look at one incident in detail, start the service in one terminal:

```sh
python -m fhir_lab serve --scenario wrong_patient --port 8080
```

And run the monitor in another:

```sh
python -m fhir_lab monitor --port 8080 --samples 5 --interval 1
```

The result is HTTP 200 but a failed transaction: `subject_mismatch`. Stop the service and restart it with `--scenario healthy` to clear the fault.

## Design

```mermaid
flowchart LR
    Monitor -->|Search request| MockService[Mock FHIR service]
    MockService -->|Bundle| Monitor
    Monitor --> Contract[Contract checks]
    Contract --> Events[JSON events]
    Events --> Summary[Window SLI / p95]
    Summary --> Gate[Exit code]
```

The monitor evaluates the status code, response format, expected document and subject, uniqueness, attachment metadata, and latency (120 ms by default). It doesn't print document payloads. Everything is local, no patient identifiers from real systems, no credentials or employer code.

The following faults are exercised by the suite:

| Scenario | Result |
|---|---|
| healthy | ok |
| unavailable | http_503 |
| rate_limited | http_429 |
| slow | slow_transaction |
| timeout | timeout |
| malformed | invalid_json |
| wrong_patient | subject_mismatch |
| duplicate | duplicate_id |
| empty | fixture_missing |
| invalid_content | invalid_document |

The sample success SLI is valid, timely transactions divided by all attempts. The summary also reports p95 latency (including failures) and the integer error budget for that sample. A short, deliberately faulted sample is **not** a production SLO.

Monitoring exits 0 if the sample meets the target and 2 otherwise. The demo suite exits 0 if every known scenario is classified correctly, including expected failures.

## Notes

- [Design decisions](docs/design.md)
- [Incident drill and triage](docs/runbook.md)
- [Local verification](docs/verification.txt)

This is a limited contract check for a known synthetic fixture, not a complete FHIR server or profile validator. It uses a loopback-only socket timeout with measured transaction latency and doesn't implement auth, retry, distributed tracing or production storage. GitHub Actions is configured for 3.11–3.13; see the Actions tab for actual hosted results.

FHIR references: [R4 DocumentReference](https://hl7.org/fhir/R4/documentreference.html), [R4 REST](https://hl7.org/fhir/R4/http.html), [R4 Bundle](https://hl7.org/fhir/R4/bundle.html).

Independent learning project. Initial implementation prepared with AI assistance; personal review, experimentation and subsequent changes should be reflected in the repository history.
