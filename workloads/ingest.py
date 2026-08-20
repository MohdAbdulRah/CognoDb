"""
Ingest Benchmark
=================
Measures data loading throughput:  nodes/sec, relationships/sec,
and total wall-clock time.
"""

import time
from pathlib import Path
from connectors.base import GraphDBConnector


def run_ingest_benchmark(connector: GraphDBConnector,
                         nodes_csv: Path,
                         rels_csv: Path) -> dict:
    """
    Load nodes then relationships, timing each phase separately.

    Returns
    -------
    dict with keys: nodes_loaded, rels_loaded, node_time_s,
    rel_time_s, total_time_s, nodes_per_sec, rels_per_sec.
    """
    print(f"\n  ── Ingest benchmark: {connector.name} ──")

    # clear any leftover data from a prior run
    print("    → Clearing existing data …")
    connector.clear_data()

    # ── load nodes ───────────────────────────────────────────────
    print("    → Loading nodes …")
    t0 = time.perf_counter()
    node_count = connector.load_nodes(nodes_csv)
    node_time = time.perf_counter() - t0

    # ── create indexes before loading relationships (helps MATCH) ─
    print("    → Creating indexes …")
    connector.create_index("node_id")
    connector.create_index("category")
    connector.create_index("age")

    # ── load relationships ───────────────────────────────────────
    print("    → Loading relationships …")
    t0 = time.perf_counter()
    rel_count = connector.load_relationships(rels_csv)
    rel_time = time.perf_counter() - t0

    total_time = node_time + rel_time
    nodes_per_sec = node_count / node_time if node_time > 0 else 0
    rels_per_sec = rel_count / rel_time if rel_time > 0 else 0

    results = {
        "nodes_loaded": node_count,
        "rels_loaded": rel_count,
        "node_load_time_s": round(node_time, 3),
        "rel_load_time_s": round(rel_time, 3),
        "total_load_time_s": round(total_time, 3),
        "nodes_per_sec": round(nodes_per_sec, 1),
        "rels_per_sec": round(rels_per_sec, 1),
    }

    print(f"    ✓ {node_count:,} nodes in {node_time:.1f}s "
          f"({nodes_per_sec:,.0f} nodes/s)")
    print(f"    ✓ {rel_count:,} rels  in {rel_time:.1f}s "
          f"({rels_per_sec:,.0f} rels/s)")

    return results
