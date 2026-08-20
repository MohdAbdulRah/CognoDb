"""
Benchmark Runner
=================
Orchestrates the full benchmark suite for one connector:
  1. Ingest data
  2. Traversals
  3. Lookups
  4. Aggregations
  5. Mixed workload
  6. Footprint collection
"""

import csv
from pathlib import Path

from connectors.base import GraphDBConnector
from workloads.ingest import run_ingest_benchmark
from workloads.traversal import run_traversal_benchmark
from workloads.lookup import run_lookup_benchmark
from workloads.aggregation import run_aggregation_benchmark
from workloads.mixed import run_mixed_benchmark
from harness.results import save_results


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
NODES_CSV = DATA_DIR / "nodes.csv"
RELS_CSV = DATA_DIR / "relationships.csv"


def _load_node_ids() -> list[int]:
    """Read all node IDs from the nodes CSV."""
    with open(NODES_CSV, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return [int(row["node_id"]) for row in reader]


def run_full_benchmark(connector: GraphDBConnector,
                       skip_mixed: bool = False) -> dict:
    """
    Execute the complete benchmark suite on one platform.

    Parameters
    ----------
    connector  : a configured and connected GraphDBConnector
    skip_mixed : set True to skip the time-consuming mixed workload

    Returns
    -------
    dict with all metrics, also saved to results/ as JSON.
    """
    platform = connector.name
    slug = platform.lower().replace(" ", "_").replace("(", "").replace(")", "")

    print(f"\n{'='*60}")
    print(f"  BENCHMARKING: {platform}")
    print(f"  Tier: {connector.tier_specs}")
    print(f"{'='*60}")

    all_results = {"platform": platform, "tier_specs": connector.tier_specs}

    # ── 1. Ingest ────────────────────────────────────────────────
    print("\n[1/6] Data Loading")
    ingest = run_ingest_benchmark(connector, NODES_CSV, RELS_CSV)
    all_results["ingest"] = ingest

    # ── 2. Traversals ────────────────────────────────────────────
    print("\n[2/6] Traversal Queries")
    node_ids = _load_node_ids()
    traversals = run_traversal_benchmark(connector, node_ids)
    all_results["traversals"] = traversals

    # ── 3. Lookups ───────────────────────────────────────────────
    print("\n[3/6] Lookup Queries")
    lookups = run_lookup_benchmark(connector, node_ids)
    all_results["lookups"] = lookups

    # ── 4. Aggregations ──────────────────────────────────────────
    print("\n[4/6] Aggregation Queries")
    aggregations = run_aggregation_benchmark(connector)
    all_results["aggregations"] = aggregations

    # ── 5. Mixed Workload ────────────────────────────────────────
    if skip_mixed:
        print("\n[5/6] Mixed Workload — SKIPPED")
        all_results["mixed"] = {"skipped": True}
    else:
        print("\n[5/6] Mixed Workload")
        mixed = run_mixed_benchmark(connector)
        all_results["mixed"] = mixed

    # ── 6. Footprint ─────────────────────────────────────────────
    print("\n[6/6] Resource Footprint")
    footprint = connector.get_footprint()
    all_results["footprint"] = footprint
    print(f"    {footprint}")

    # ── Save results ─────────────────────────────────────────────
    save_results(slug, all_results)

    print(f"\n{'='*60}")
    print(f"  ✓ Benchmark complete for {platform}")
    print(f"{'='*60}\n")

    return all_results
