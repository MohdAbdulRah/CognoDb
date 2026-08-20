#!/usr/bin/env python3
"""
CognoDB Cloud Benchmark Suite – Main Entry Point
==================================================
Benchmarks CognoDB Cloud against Neo4j Aura, Memgraph, ArangoDB,
and TigerGraph on the same dataset and workloads.

Usage
-----
    # Run all platforms
    python run_benchmark.py --platforms cognodb,neo4j,memgraph,arangodb,tigergraph

    # Run a single platform
    python run_benchmark.py --platforms cognodb

    # Skip the mixed workload (faster)
    python run_benchmark.py --platforms cognodb --skip-mixed

    # Only generate charts from existing results
    python run_benchmark.py --charts-only

Environment
-----------
Copy .env.example to .env and fill in connection details for each
platform.  Credentials are read from environment variables — never
commit them to the repo.
"""

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

# Ensure project root is on sys.path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from data.download_dataset import prepare_dataset
from harness.runner import run_full_benchmark
from charts.generate_charts import generate_all_charts


# ── Connector registry ──────────────────────────────────────────

CONNECTOR_MAP = {
    "cognodb": ("connectors.cognodb_connector", "CognoDBConnector"),
    "neo4j":   ("connectors.neo4j_connector",   "Neo4jConnector"),
    "memgraph":("connectors.memgraph_connector", "MemgraphConnector"),
    "arangodb":("connectors.arangodb_connector", "ArangoDBConnector"),
    "tigergraph":("connectors.tigergraph_connector", "TigerGraphConnector"),
}


def _get_connector(name: str):
    """Dynamically import and instantiate a connector by short name."""
    if name not in CONNECTOR_MAP:
        print(f"  ✗ Unknown platform: {name}")
        print(f"    Available: {', '.join(CONNECTOR_MAP)}")
        sys.exit(1)
    module_path, class_name = CONNECTOR_MAP[name]
    import importlib
    module = importlib.import_module(module_path)
    cls = getattr(module, class_name)
    return cls()


def main():
    parser = argparse.ArgumentParser(
        description="CognoDB Cloud Benchmark Suite"
    )
    parser.add_argument(
        "--platforms",
        type=str,
        default="cognodb",
        help="Comma-separated list of platforms to benchmark "
             "(default: cognodb). Options: " + ", ".join(CONNECTOR_MAP),
    )
    parser.add_argument(
        "--skip-mixed",
        action="store_true",
        help="Skip the mixed read/write workload (faster runs)",
    )
    parser.add_argument(
        "--charts-only",
        action="store_true",
        help="Only generate charts from existing results (no benchmarks)",
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip dataset download (use existing CSVs)",
    )
    args = parser.parse_args()

    if args.charts_only:
        generate_all_charts()
        return

    # ── Prepare dataset ──────────────────────────────────────────
    if not args.skip_download:
        prepare_dataset()
    else:
        print("\n=== Skipping dataset download (using existing CSVs) ===")

    # ── Run benchmarks ───────────────────────────────────────────
    platforms = [p.strip() for p in args.platforms.split(",")]
    all_results = {}

    for name in platforms:
        connector = _get_connector(name)
        try:
            connector.connect()
            results = run_full_benchmark(connector, skip_mixed=args.skip_mixed)
            all_results[name] = results
        except Exception as e:
            print(f"\n  ✗ Error benchmarking {name}: {e}")
            import traceback
            traceback.print_exc()
        finally:
            connector.close()

    # ── Generate charts ──────────────────────────────────────────
    if all_results:
        generate_all_charts()

    # ── Summary ──────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  BENCHMARK COMPLETE")
    print("=" * 60)
    print(f"  Platforms tested: {', '.join(all_results.keys())}")
    print(f"  Results saved to: results/")
    print(f"  Charts saved to:  charts/output/")
    print("=" * 60)


if __name__ == "__main__":
    main()
