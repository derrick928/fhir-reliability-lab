"""Runnable local scenario suite, plus a standalone service and monitor."""
import argparse
import math
import time
import json
import sys
import threading
from contextlib import contextmanager

from .probe import event, probe, summarize
from .service import DemoServer, SCENARIOS


@contextmanager
def running(scenario):
    server = DemoServer(("127.0.0.1", 0), scenario)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .02})
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


EXPECTED = {
    "healthy": "ok", "unavailable": "http_503", "rate_limited": "http_429",
    "slow": "slow_transaction", "timeout": "timeout", "malformed": "invalid_json",
    "wrong_patient": "subject_mismatch", "duplicate": "duplicate_id",
    "empty": "fixture_missing", "invalid_content": "invalid_document",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="Run all injected scenarios and assert outcomes")
    demo.add_argument("--scenario", choices=SCENARIOS)
    serve = sub.add_parser("serve")
    serve.add_argument("--port", type=int, default=8080)
    serve.add_argument("--scenario", choices=SCENARIOS, default="healthy")
    monitor = sub.add_parser("monitor")
    monitor.add_argument("--port", type=int, default=8080)
    monitor.add_argument("--samples", type=int, default=5, choices=range(1, 101), metavar="1..100")
    monitor.add_argument("--timeout", type=float, default=.5)
    monitor.add_argument("--latency-ms", type=float, default=120)
    monitor.add_argument("--target", type=float, default=99)
    monitor.add_argument("--interval", type=float, default=0, help="Seconds between sample starts, 0..60")
    args = parser.parse_args()
    if args.command == "serve":
        with DemoServer(("127.0.0.1", args.port), args.scenario) as server:
            print(f"Synthetic service: http://127.0.0.1:{server.server_port}", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
        return 0
    if args.command == "demo":
        results = []
        for scenario in ([args.scenario] if args.scenario else SCENARIOS):
            with running(scenario) as port:
                result = probe(port, .5, 120)
            expected = EXPECTED[scenario]
            passed = result.reason == expected
            print(json.dumps({**event(result, scenario), "expected": expected,
                              "scenario_passed": passed}), flush=True)
            results.append(passed)
        print(json.dumps({"event": "demo_summary", "scenarios": len(results),
                          "passed": sum(results)}))
        return 0 if all(results) else 1
    try:
        if not math.isfinite(args.interval) or not 0 <= args.interval <= 60:
            raise ValueError("Interval must be between 0 and 60 seconds")
        observations = []
        for index in range(args.samples):
            started = time.monotonic()
            result = probe(args.port, args.timeout, args.latency_ms)
            print(json.dumps(event(result, "monitor")))
            observations.append(result)
            if index < args.samples - 1:
                time.sleep(max(0, args.interval - (time.monotonic() - started)))
        summary = summarize(observations, args.target)
        print(json.dumps({"event": "window_summary", **summary}))
        return 0 if summary["within_target"] else 2
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
