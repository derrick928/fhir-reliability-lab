"""Time and validate the synthetic search transaction without logging payloads."""
from __future__ import annotations

import http.client
import json
import math
import socket
import time
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from .service import DOC_ID, MEDIA_TYPE, PATIENT_ID

MAX_BODY_BYTES = 64 * 1024


@dataclass(frozen=True)
class Result:
    ok: bool
    reason: str
    latency_ms: float
    http_status: int | None = None


def contract_issue(bundle: object) -> str | None:
    """Check only the explicit synthetic contract, not full FHIR conformance."""
    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle" or bundle.get("type") != "searchset":
        return "invalid_bundle"
    entries = bundle.get("entry")
    if not isinstance(entries, list):
        return "invalid_entries"
    if type(bundle.get("total")) is not int or bundle["total"] != len(entries):
        return "count_mismatch"
    if not entries:
        return "fixture_missing"
    seen = set()
    for entry in entries:
        doc = entry.get("resource") if isinstance(entry, dict) else None
        if not isinstance(doc, dict) or doc.get("resourceType") != "DocumentReference":
            return "invalid_resource"
        doc_id = doc.get("id")
        if not isinstance(doc_id, str) or not doc_id:
            return "invalid_id"
        if doc_id in seen:
            return "duplicate_id"
        seen.add(doc_id)
        subject = doc.get("subject")
        if not isinstance(subject, dict) or subject.get("reference") != f"Patient/{PATIENT_ID}":
            return "subject_mismatch"
        contents = doc.get("content")
        if doc.get("status") != "current" or not isinstance(contents, list) or not contents:
            return "invalid_document"
        for content in contents:
            attachment = content.get("attachment") if isinstance(content, dict) else None
            if not isinstance(attachment, dict) or not attachment.get("contentType") or not (attachment.get("url") or attachment.get("data")):
                return "invalid_attachment"
    if seen != {DOC_ID}:
        return "unexpected_fixture"
    return None


def probe(port: int, timeout: float, latency_limit_ms: float) -> Result:
    if not 1 <= port <= 65535 or not math.isfinite(timeout) or not 0 < timeout <= 10:
        raise ValueError("Invalid port or timeout")
    if not math.isfinite(latency_limit_ms) or latency_limit_ms <= 0:
        raise ValueError("Invalid latency limit")
    start = time.perf_counter()
    status = None

    def finish(reason):
        elapsed = (time.perf_counter() - start) * 1000
        if reason == "ok" and elapsed > latency_limit_ms:
            reason = "slow_transaction"
        return Result(reason == "ok", reason, round(elapsed, 2), status)

    # Loopback only: this demonstration cannot accidentally query production.
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("GET", f"/fhir/DocumentReference?patient={PATIENT_ID}",
                     headers={"Accept": MEDIA_TYPE})
        reply = conn.getresponse()
        status = reply.status
        if status != 200:
            return finish(f"http_{status}")
        if reply.getheader("Content-Type", "").split(";")[0].lower().strip() != MEDIA_TYPE:
            return finish("unexpected_media_type")
        body = reply.read(MAX_BODY_BYTES + 1)
        if len(body) > MAX_BODY_BYTES:
            return finish("body_limit_exceeded")
        try:
            payload = json.loads(body)
        except (UnicodeDecodeError, ValueError):
            return finish("invalid_json")
        return finish(contract_issue(payload) or "ok")
    except (socket.timeout, TimeoutError):
        return finish("timeout")
    except (OSError, http.client.HTTPException):
        return finish("transport_error")
    finally:
        conn.close()


def summarize(results: list[Result], slo_percent: float = 99.0) -> dict:
    if not results:
        raise ValueError("At least one observation is required")
    if not math.isfinite(slo_percent) or not 0 < slo_percent <= 100:
        raise ValueError("SLO must be between 0 and 100")
    count = len(results)
    passed = sum(r.ok for r in results)
    ratio = 100 * passed / count
    times = sorted(r.latency_ms for r in results)
    return {
        "observations": count, "successful": passed, "success_percent": round(ratio, 2),
        "target_percent": slo_percent, "within_target": ratio >= slo_percent,
        "allowed_failures_at_target": math.floor(count * (100 - slo_percent) / 100 + 1e-12),
        "p95_latency_ms": times[math.ceil(.95 * count) - 1],
        "failed_by_reason": dict(sorted(Counter(r.reason for r in results if not r.ok).items())),
        "note": "Synthetic sample; not evidence of production availability.",
    }


def event(result: Result, scenario: str) -> dict:
    return {"event": "synthetic_probe", "observed_at": datetime.now(timezone.utc).isoformat(),
            "scenario": scenario, **asdict(result)}
