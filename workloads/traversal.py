"""
Traversal Benchmark
====================
Measures 1-hop, 2-hop and 3-hop query latencies from randomly
selected start nodes.  Reports p50 and p95 latency in milliseconds.
"""

import random
import time

from connectors.base import GraphDBConnector
from harness.stats import compute_percentiles


# Number of random start nodes to sample
NUM_START_NODES = 50

# Measured iterations per start node (after warm-up)
ITERATIONS = 100

# Warm-up iterations (discarded)
WARMUP = 10


def run_traversal_benchmark(connector: GraphDBConnector,
                            node_ids: list[int],
                            seed: int = 42) -> dict:
    """
    Run 1/2/3-hop traversals from random start nodes.

    Parameters
    ----------
    connector : connected GraphDBConnector
    node_ids  : list of all valid node IDs in the dataset
    seed      : random seed for reproducibility

    Returns
    -------
    dict keyed by "1_hop", "2_hop", "3_hop" each containing p50_ms, p95_ms.
    """
    rng = random.Random(seed)
    start_nodes = rng.sample(node_ids, min(NUM_START_NODES, len(node_ids)))

    results = {}

    for hops in (1, 2, 3):
        label = f"{hops}_hop"
        print(f"\n    → Traversal {label} ({ITERATIONS} iters × "
              f"{len(start_nodes)} start nodes) …")
        latencies = []

        for sid in start_nodes:
            # warm-up
            for _ in range(WARMUP):
                connector.traverse(sid, hops)

            # measured runs
            for _ in range(ITERATIONS):
                t0 = time.perf_counter()
                connector.traverse(sid, hops)
                elapsed_ms = (time.perf_counter() - t0) * 1000
                latencies.append(elapsed_ms)

        pcts = compute_percentiles(latencies)
        results[label] = pcts
        print(f"      p50 = {pcts['p50']:.2f} ms  |  p95 = {pcts['p95']:.2f} ms")

    return results
