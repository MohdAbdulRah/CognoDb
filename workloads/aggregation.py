"""
Aggregation Benchmark
======================
Measures COUNT / GROUP BY style query latencies.
Reports p50 and p95 in milliseconds.
"""

import time

from connectors.base import GraphDBConnector
from harness.stats import compute_percentiles

ITERATIONS = 100
WARMUP = 10


def run_aggregation_benchmark(connector: GraphDBConnector) -> dict:
    """
    Run aggregate count-by-category queries.

    Returns
    -------
    dict with "count_by_category" containing p50_ms and p95_ms.
    """
    results = {}

    print(f"\n    → Aggregation COUNT GROUP BY 'category' "
          f"({ITERATIONS} iterations) …")

    # warm-up
    for _ in range(WARMUP):
        connector.aggregate_count_by("category")

    latencies = []
    for _ in range(ITERATIONS):
        t0 = time.perf_counter()
        connector.aggregate_count_by("category")
        elapsed_ms = (time.perf_counter() - t0) * 1000
        latencies.append(elapsed_ms)

    pcts = compute_percentiles(latencies)
    results["count_by_category"] = pcts
    print(f"      p50 = {pcts['p50']:.2f} ms  |  p95 = {pcts['p95']:.2f} ms")

    return results
