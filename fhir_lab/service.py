"""Local synthetic FHIR search endpoint with deterministic failure injection."""
from __future__ import annotations

import copy
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

PATIENT_ID = "synthetic-001"
DOC_ID = "synthetic-doc-001"
MEDIA_TYPE = "application/fhir+json"
SCENARIOS = ("healthy", "unavailable", "rate_limited", "slow", "timeout",
             "malformed", "wrong_patient", "duplicate", "empty", "invalid_content")
DOCUMENT = {
    "resourceType": "DocumentReference",
    "id": DOC_ID,
    "status": "current",
    "subject": {"reference": f"Patient/{PATIENT_ID}"},
    "content": [{"attachment": {
        "contentType": "text/plain",
        "data": "U3ludGhldGljIGRlbW8gb25seQ==",
        "title": "Synthetic fixture"
    }}],
}


def outcome(code: str) -> dict:
    return {"resourceType": "OperationOutcome",
            "issue": [{"severity": "error", "code": code}]}


def search_bundle(scenario: str) -> dict:
    doc = copy.deepcopy(DOCUMENT)
    docs = [doc]
    if scenario == "wrong_patient":
        doc["subject"]["reference"] = "Patient/synthetic-999"
    elif scenario == "duplicate":
        docs += [copy.deepcopy(doc)]
    elif scenario == "empty":
        docs = []
    elif scenario == "invalid_content":
        doc["content"] = []
    return {"resourceType": "Bundle", "type": "searchset", "total": len(docs),
            "entry": [{"resource": d, "search": {"mode": "match"}} for d in docs]}


class DemoServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, scenario="healthy", slow_seconds=0.20,
                 timeout_seconds=0.80):
        if scenario not in SCENARIOS:
            raise ValueError("Unknown scenario")
        self.scenario = scenario
        self.slow_seconds = slow_seconds
        self.timeout_seconds = timeout_seconds
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Do not log URLs, query strings, or body data.
        pass

    def write_json(self, status: int, payload: dict | bytes, retry_after=None):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", MEDIA_TYPE)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if retry_after is not None:
            self.send_header("Retry-After", str(retry_after))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        parsed = urlsplit(self.path)
        if parsed.path == "/health":
            self.write_json(200, {"status": "process_alive"})
            return
        if parsed.path != "/fhir/DocumentReference":
            self.write_json(404, outcome("not-found"))
            return
        if parse_qs(parsed.query).get("patient") != [PATIENT_ID]:
            self.write_json(400, outcome("invalid"))
            return
        scenario = self.server.scenario
        if scenario == "unavailable":
            self.write_json(503, outcome("transient"))
        elif scenario == "rate_limited":
            self.write_json(429, outcome("throttled"), retry_after=1)
        elif scenario == "malformed":
            self.write_json(200, b'{"invalid":')
        else:
            if scenario == "slow":
                time.sleep(self.server.slow_seconds)
            if scenario == "timeout":
                time.sleep(self.server.timeout_seconds)
            self.write_json(200, search_bundle(scenario))
