"""Loopback HTTP benchmark for the optional SQLite collector.

This is synthetic CI-runner evidence, not a production capacity or SLA test.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import platform
import resource
import signal
import socket
import statistics
import threading
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIXTURE_PATH = ROOT / "schemas/decision/fixtures/valid/allow.json"
TOKEN = "prefetchguard-synthetic-benchmark-token"


def _request(url: str, *, token: str, data: bytes | None = None) -> tuple[int, bytes]:
    headers = {"Authorization": f"Bearer {token}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=15) as response:
        return response.status, response.read()


def _wait_ready(base_url: str, process: subprocess.Popen, timeout: float = 20.0) -> None:
    deadline = time.monotonic() + timeout
    last_error = "not started"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"collector exited before readiness: {process.returncode}")
        try:
            status, _ = _request(f"{base_url}/readyz", token=TOKEN)
            if status == 200:
                return
        except (OSError, urllib.error.URLError) as exc:
            last_error = str(exc)
        time.sleep(0.1)
    raise TimeoutError(f"collector readiness timed out: {last_error}")


def _process_tree_pids(root_pid: int) -> set[int]:
    """Return root and descendant PIDs on Linux; empty when /proc is unavailable."""
    proc_root = Path("/proc")
    if not proc_root.is_dir():
        return set()
    pending = [root_pid]
    found: set[int] = set()
    while pending:
        pid = pending.pop()
        if pid in found:
            continue
        found.add(pid)
        children_file = proc_root / str(pid) / "task" / str(pid) / "children"
        try:
            pending.extend(int(value) for value in children_file.read_text().split())
        except (OSError, ValueError):
            continue
    return found


def _process_tree_rss_bytes(root_pid: int) -> int | None:
    """Sum resident pages for the process tree; shared pages may be counted twice."""
    pids = _process_tree_pids(root_pid)
    if not pids:
        return None
    try:
        page_size = os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError):
        return None
    total = 0
    observed = False
    for pid in pids:
        try:
            fields = (Path("/proc") / str(pid) / "statm").read_text().split()
            if len(fields) >= 2:
                total += int(fields[1]) * page_size
                observed = True
        except (OSError, ValueError):
            continue
    return total if observed else None


def _sample_process_tree_rss(
    root_pid: int, stop_event: threading.Event, peak: list[int]
) -> None:
    while not stop_event.is_set():
        current = _process_tree_rss_bytes(root_pid)
        if current is not None:
            peak[0] = max(peak[0], current)
        stop_event.wait(0.02)


def run_benchmark(
    request_count: int, batch_size: int, concurrency: int, workers: int = 1
) -> dict:
    if not 1 <= request_count <= 10_000:
        raise ValueError("request_count must be between 1 and 10000")
    if not 1 <= batch_size <= 100:
        raise ValueError("batch_size must be between 1 and 100")
    if not 1 <= concurrency <= 64:
        raise ValueError("concurrency must be between 1 and 64")
    if not 1 <= workers <= 8:
        raise ValueError("workers must be between 1 and 8")

    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="prefetchguard-capacity-") as directory:
        database_path = Path(directory) / "events.sqlite3"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base_url = f"http://127.0.0.1:{port}"
        environment = os.environ.copy()
        environment["PREFETCHGUARD_API_TOKEN"] = TOKEN
        environment["PREFETCHGUARD_DB"] = str(database_path)
        environment["PYTHONPATH"] = str(ROOT / "services/collector/src")
        command = [
            sys.executable,
            "-m",
            "uvicorn",
            "prefetchguard_collector.asgi:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "error",
            "--workers",
            str(workers),
        ]
        process = subprocess.Popen(
            command,
            cwd=ROOT,
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        request_latencies = []
        completed_events = 0
        peak_process_tree_rss = [0]
        sampler_stop = threading.Event()
        sampler = threading.Thread(
            target=_sample_process_tree_rss,
            args=(process.pid, sampler_stop, peak_process_tree_rss),
            daemon=True,
        )
        sampler.start()
        try:
            _wait_ready(base_url, process)
            wall_started = time.perf_counter()

            def send_batch(batch_index: int) -> tuple[float, int]:
                events = []
                for item_index in range(batch_size):
                    event_index = batch_index * batch_size + item_index
                    record = dict(fixture)
                    record["occurredAt"] = (
                        datetime(2026, 1, 1, tzinfo=timezone.utc)
                        .replace(microsecond=event_index % 1_000_000)
                        .isoformat(timespec="microseconds")
                        .replace("+00:00", "Z")
                    )
                    events.append(
                        {
                            "eventId": f"bench-{batch_index:06d}-{item_index:03d}",
                            "decisionRecord": record,
                        }
                    )
                body = json.dumps(
                    {"schemaVersion": "1.0.0", "events": events},
                    separators=(",", ":"),
                ).encode("utf-8")
                started = time.perf_counter()
                status, response_body = _request(
                    f"{base_url}/v1/events:batch", token=TOKEN, data=body
                )
                elapsed = time.perf_counter() - started
                if status not in (200, 207):
                    raise RuntimeError(f"unexpected ingestion status: {status}")
                response = json.loads(response_body)
                if response.get("rejected"):
                    raise RuntimeError(f"collector rejected synthetic events: {response['rejected']}")
                return elapsed, len(response.get("accepted", []))

            with concurrent.futures.ThreadPoolExecutor(
                max_workers=concurrency
            ) as executor:
                futures = [
                    executor.submit(send_batch, batch_index)
                    for batch_index in range(request_count)
                ]
                for future in concurrent.futures.as_completed(futures):
                    latency, accepted = future.result()
                    request_latencies.append(latency)
                    completed_events += accepted

            wall_seconds = time.perf_counter() - wall_started
            status, body = _request(
                f"{base_url}/v1/events?limit=1&offset=0", token=TOKEN
            )
            if status != 200:
                raise RuntimeError(f"query verification failed: {status}")
            stored_events = json.loads(body)["total"]
            if stored_events != completed_events:
                raise AssertionError(
                    f"stored event count {stored_events} != accepted {completed_events}"
                )
        finally:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            sampler_stop.set()
            sampler.join(timeout=2)

        if process.returncode != 0:
            raise RuntimeError(f"collector did not shut down cleanly: {process.returncode}")
        latencies = sorted(request_latencies)

        def percentile(fraction: float) -> float:
            if not latencies:
                return 0.0
            index = min(len(latencies) - 1, int((len(latencies) - 1) * fraction))
            return round(latencies[index] * 1000, 3)

        try:
            max_rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        except (AttributeError, OSError):
            max_rss = None

        return {
            "schemaVersion": "1.0.0",
            "environment": {
                "python": sys.version,
                "platform": platform.platform(),
                "sqlite": __import__("sqlite3").sqlite_version,
                "commit": os.environ.get(
                    "PREFETCHGUARD_BENCHMARK_HEAD_SHA",
                    os.environ.get("GITHUB_SHA", "not-provided"),
                ),
                "workflowCommit": os.environ.get("GITHUB_SHA", "not-provided"),
                "runner": os.environ.get("RUNNER_OS", "local"),
            },
            "workload": {
                "transport": "loopback HTTP via Uvicorn",
                "requests": request_count,
                "batchSize": batch_size,
                "concurrency": concurrency,
                "workers": workers,
                "requestedEvents": request_count * batch_size,
            },
            "results": {
                "completedRequests": len(request_latencies),
                "acceptedEvents": completed_events,
                "storedEvents": stored_events,
                "wallSeconds": round(wall_seconds, 6),
                "requestsPerSecond": round(len(request_latencies) / wall_seconds, 3),
                "eventsPerSecond": round(completed_events / wall_seconds, 3),
                "requestLatencyMs": {
                    "p50": percentile(0.50),
                    "p95": percentile(0.95),
                    "p99": percentile(0.99),
                    "mean": round(statistics.mean(latencies) * 1000, 3),
                },
                "childMaxRssRaw": max_rss,
                "childMaxRssUnit": "KiB on Linux; platform-dependent elsewhere",
                "processTreePeakRssBytes": peak_process_tree_rss[0] or None,
                "processTreeRssMethod": (
                    "sum of resident pages for Uvicorn parent and descendants; "
                    "shared pages may be counted more than once"
                    if peak_process_tree_rss[0]
                    else "unavailable (requires Linux /proc)"
                ),
                "serverExitCode": process.returncode,
            },
            "limitations": [
                "Synthetic workload and ephemeral CI runner only.",
                "One host and one local SQLite file; worker count is reported, but "
                "this is not multi-node or HA evidence.",
                "Process-tree RSS sums per-process resident pages and may double-count "
                "shared pages; it is not cgroup memory.",
                "Latency includes loopback HTTP and client overhead.",
                "No disk-full, network partition, cross-process contention, or long-duration soak test.",
                "No SLA, RPO/RTO, or production-readiness claim.",
            ],
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=10)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument(
        "--output", type=Path, default=Path("collector-capacity-report.json")
    )
    args = parser.parse_args()
    report = run_benchmark(
        args.requests, args.batch_size, args.concurrency, args.workers
    )
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    print(f"Report: {args.output}")


if __name__ == "__main__":
    main()
