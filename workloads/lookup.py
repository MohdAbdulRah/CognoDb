"""
Lookup Benchmark
=================
Measures point-lookup and indexed/filtered-lookup latencies.
Reports p50 and p95 in milliseconds.
"""

import random
import time

from connectors.base import GraphDBConnector
from harness.stats import compute_percentiles

ITERATIONS = 100
WARMUP = 10
NUM_SAMPLES = 100

CATEGORIES = ["technology", "sports", "music", "science", "art",
              "politics", "travel", "food", "gaming", "education"]


def run_lookup_benchmark(connector: GraphDBConnector,
                         node_ids: list[int],
                         seed: int = 42) -> dict:
    """
    Run point lookups and filtered lookups.

    Returns
    -------
    dict with "point_lookup" and "filtered_lookup", each containing
    p50_ms and p95_ms.
    """
    rng = random.Random(seed)
    results = {}

    # ── Point Lookup ─────────────────────────────────────────────
    sample_ids = rng.sample(node_ids, min(NUM_SAMPLES, len(node_ids)))
    print(f"\n    → Point lookup ({ITERATIONS} iters × {len(sample_ids)} nodes) …")

    latencies = []
    # warm-up
    for nid in sample_ids[:WARMUP]:
        connector.point_lookup(nid)

    for nid in sample_ids:
        for _ in range(ITERATIONS):
            t0 = time.perf_counter()
            connector.point_lookup(nid)
            elapsed_ms = (time.perf_counter() - t0) * 1000
            latencies.append(elapsed_ms)

    pcts = compute_percentiles(latencies)
    results["point_lookup"] = pcts
    print(f"      p50 = {pcts['p50']:.2f} ms  |  p95 = {pcts['p95']:.2f} ms")

    # ── Filtered Lookup (indexed property: category) ─────────────
    sample_cats = [rng.choice(CATEGORIES) for _ in range(NUM_SAMPLES)]
    print(f"\n    → Filtered lookup on 'category' index "
          f"({ITERATIONS} iters × {len(sample_cats)} values) …")

    latencies = []
    for cat in sample_cats[:WARMUP]:
        connector.filtered_lookup("category", cat)

    for cat in sample_cats:
        for _ in range(ITERATIONS):
            t0 = time.perf_counter()
            connector.filtered_lookup("category", cat)
            elapsed_ms = (time.perf_counter() - t0) * 1000
            latencies.append(elapsed_ms)

    pcts = compute_percentiles(latencies)
    results["filtered_lookup"] = pcts
    results["indexed_properties"] = ["node_id", "category", "age"]
    print(f"      p50 = {pcts['p50']:.2f} ms  |  p95 = {pcts['p95']:.2f} ms")

    return results
