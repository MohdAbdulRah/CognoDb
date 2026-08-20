"""
Mixed Workload Benchmark
=========================
Measures sustained queries-per-second under concurrent read/write
traffic at multiple concurrency levels (1, 10, 40 clients).

Read/write mix: 80 % reads (random point lookups), 20 % writes
(insert new nodes with unique IDs).
"""

import random
import time
import threading
from collections import defaultdict

from connectors.base import GraphDBConnector

# Concurrency levels to sweep
CONCURRENCY_LEVELS = [1, 10, 40]

# How long to sustain each level (seconds)
DURATION_S = 30

# Fraction of operations that are writes
WRITE_RATIO = 0.2

# Node ID offset so writes don't collide with existing data
WRITE_ID_START = 100_000

CATEGORIES = ["technology", "sports", "music", "science", "art",
              "politics", "travel", "food", "gaming", "education"]


def _worker(connector: GraphDBConnector, duration: float,
            write_ratio: float, rng_seed: int,
            counter: dict, lock: threading.Lock,
            stop_event: threading.Event) -> None:
    """Single worker thread: loop read/write ops until duration expires."""
    rng = random.Random(rng_seed)
    local_reads = 0
    local_writes = 0
    write_id = WRITE_ID_START + rng_seed * 100_000

    deadline = time.monotonic() + duration

    while time.monotonic() < deadline and not stop_event.is_set():
        try:
            if rng.random() < write_ratio:
                # write operation
                write_id += 1
                props = {
                    "node_id": write_id,
                    "name": f"mixed_user_{write_id}",
                    "age": rng.randint(18, 75),
                    "category": rng.choice(CATEGORIES),
                }
                connector.write_node(props)
                local_writes += 1
            else:
                # read operation
                connector.read_random_node()
                local_reads += 1
        except Exception:
            pass   # count only successful ops

    with lock:
        counter["reads"] += local_reads
        counter["writes"] += local_writes
        counter["total"] += local_reads + local_writes


def run_mixed_benchmark(connector: GraphDBConnector,
                        concurrency_levels: list[int] | None = None,
                        duration_s: float = DURATION_S) -> dict:
    """
    Run mixed read/write workload at each concurrency level.

    Returns
    -------
    dict keyed by concurrency level, each containing
    reads, writes, total_ops, elapsed_s, qps.
    """
    if concurrency_levels is None:
        concurrency_levels = CONCURRENCY_LEVELS

    results = {}

    for n_clients in concurrency_levels:
        print(f"\n    → Mixed workload: {n_clients} concurrent clients, "
              f"{duration_s}s, {int(WRITE_RATIO*100)}% writes …")

        counter = defaultdict(int)
        lock = threading.Lock()
        stop_event = threading.Event()

        threads = []
        t_start = time.perf_counter()
        for tid in range(n_clients):
            t = threading.Thread(
                target=_worker,
                args=(connector, duration_s, WRITE_RATIO, tid,
                      counter, lock, stop_event),
                daemon=True,
            )
            threads.append(t)
            t.start()

        for t in threads:
            t.join(timeout=duration_s + 30)

        elapsed = time.perf_counter() - t_start
        qps = counter["total"] / elapsed if elapsed > 0 else 0

        level_results = {
            "concurrency": n_clients,
            "reads": counter["reads"],
            "writes": counter["writes"],
            "total_ops": counter["total"],
            "elapsed_s": round(elapsed, 2),
            "qps": round(qps, 1),
            "read_write_ratio": f"{int((1-WRITE_RATIO)*100)}/{int(WRITE_RATIO*100)}",
        }
        results[f"{n_clients}_clients"] = level_results

        print(f"      Total ops: {counter['total']:,}  |  "
              f"QPS: {qps:,.1f}  |  "
              f"Reads: {counter['reads']:,}  |  "
              f"Writes: {counter['writes']:,}")

    return results
