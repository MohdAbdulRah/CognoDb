"""
Chart Generator
================
Reads benchmark results from the results/ directory and produces
comparison charts saved as PNGs in charts/output/.

Charts produced:
  1. Ingest throughput (bar chart)
  2. Traversal latency by hop depth (grouped bar chart)
  3. Lookup latency comparison (grouped bar chart)
  4. Aggregation latency comparison (bar chart)
  5. Mixed workload QPS vs concurrency (line chart)
"""

import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                  # headless rendering
import matplotlib.pyplot as plt
import numpy as np

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"
OUTPUT_DIR  = Path(__file__).resolve().parent / "output"


# ── colour palette ───────────────────────────────────────────────
COLORS = ["#3B82F6", "#10B981", "#F59E0B", "#EF4444", "#8B5CF6"]


def _load_latest_results() -> dict:
    """Load the most recent result file per platform."""
    latest = {}
    for fp in sorted(RESULTS_DIR.glob("*.json")):
        with open(fp, encoding="utf-8") as f:
            data = json.load(f)
        name = data["platform"]
        latest[name] = data["results"]
    return latest


def _save_fig(fig, name: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"{name}.png"
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"  [v] Saved chart: {path}")
    return path


# ── 1. Ingest throughput ─────────────────────────────────────────

def chart_ingest(data: dict) -> Path:
    platforms = list(data.keys())
    nodes_ps = [data[p].get("ingest", {}).get("nodes_per_sec", 0) for p in platforms]
    rels_ps  = [data[p].get("ingest", {}).get("rels_per_sec", 0) for p in platforms]

    x = np.arange(len(platforms))
    width = 0.35

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(x - width/2, nodes_ps, width, label="Nodes/sec", color=COLORS[0])
    ax.bar(x + width/2, rels_ps,  width, label="Rels/sec",  color=COLORS[1])
    ax.set_xlabel("Platform")
    ax.set_ylabel("Throughput (ops/sec)")
    ax.set_title("Data Ingest Throughput")
    ax.set_xticks(x)
    ax.set_xticklabels(platforms, rotation=15, ha="right")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    return _save_fig(fig, "ingest_throughput")


# ── 2. Traversal latency ────────────────────────────────────────

def chart_traversal(data: dict) -> Path:
    platforms = list(data.keys())
    hops = ["1_hop", "2_hop", "3_hop"]
    n = len(platforms)
    x = np.arange(len(hops))
    width = 0.8 / n

    fig, ax = plt.subplots(figsize=(10, 5))
    for i, plat in enumerate(platforms):
        vals = [data[plat].get("traversals", {}).get(h, {}).get("p50", 0) for h in hops]
        ax.bar(x + i * width, vals, width, label=plat, color=COLORS[i % len(COLORS)])

    ax.set_xlabel("Hop Depth")
    ax.set_ylabel("p50 Latency (ms)")
    ax.set_title("Traversal Latency (p50) by Hop Depth")
    ax.set_xticks(x + width * (n - 1) / 2)
    ax.set_xticklabels(["1-hop", "2-hop", "3-hop"])
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    return _save_fig(fig, "traversal_latency")


# ── 3. Lookup latency ───────────────────────────────────────────

def chart_lookup(data: dict) -> Path:
    platforms = list(data.keys())
    lookup_types = ["point_lookup", "filtered_lookup"]
    n = len(platforms)
    x = np.arange(len(lookup_types))
    width = 0.8 / n

    fig, ax = plt.subplots(figsize=(10, 5))
    for i, plat in enumerate(platforms):
        vals = [data[plat].get("lookups", {}).get(lt, {}).get("p50", 0) for lt in lookup_types]
        ax.bar(x + i * width, vals, width, label=plat, color=COLORS[i % len(COLORS)])

    ax.set_xlabel("Lookup Type")
    ax.set_ylabel("p50 Latency (ms)")
    ax.set_title("Lookup Latency (p50)")
    ax.set_xticks(x + width * (n - 1) / 2)
    ax.set_xticklabels(["Point Lookup", "Filtered Lookup"])
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    return _save_fig(fig, "lookup_latency")


# ── 4. Aggregation latency ──────────────────────────────────────

def chart_aggregation(data: dict) -> Path:
    platforms = list(data.keys())
    p50s = [data[p].get("aggregations", {}).get("count_by_category", {}).get("p50", 0) for p in platforms]
    p95s = [data[p].get("aggregations", {}).get("count_by_category", {}).get("p95", 0) for p in platforms]

    x = np.arange(len(platforms))
    width = 0.35

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(x - width/2, p50s, width, label="p50", color=COLORS[0])
    ax.bar(x + width/2, p95s, width, label="p95", color=COLORS[3])
    ax.set_xlabel("Platform")
    ax.set_ylabel("Latency (ms)")
    ax.set_title("Aggregation Latency (COUNT GROUP BY category)")
    ax.set_xticks(x)
    ax.set_xticklabels(platforms, rotation=15, ha="right")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    return _save_fig(fig, "aggregation_latency")


# ── 5. Mixed workload QPS ───────────────────────────────────────

def chart_mixed(data: dict) -> Path:
    platforms = list(data.keys())
    conc_keys = ["1_clients", "10_clients", "40_clients"]
    conc_labels = [1, 10, 40]

    fig, ax = plt.subplots(figsize=(10, 5))
    for i, plat in enumerate(platforms):
        mixed = data[plat].get("mixed", {})
        if mixed.get("skipped"):
            continue
        qps_vals = [mixed.get(ck, {}).get("qps", 0) for ck in conc_keys]
        ax.plot(conc_labels, qps_vals, marker="o", label=plat,
                color=COLORS[i % len(COLORS)], linewidth=2)

    ax.set_xlabel("Concurrent Clients")
    ax.set_ylabel("Queries per Second (QPS)")
    ax.set_title("Mixed Workload: QPS vs Concurrency")
    ax.set_xticks(conc_labels)
    ax.legend()
    ax.grid(alpha=0.3)
    return _save_fig(fig, "mixed_qps")


# ── Main ─────────────────────────────────────────────────────────

def generate_all_charts() -> list[Path]:
    """Generate all charts from the latest results. Returns paths."""
    print("\n=== Generating Charts ===\n")
    data = _load_latest_results()
    if not data:
        print("  [*] No results found in results/ directory.")
        return []

    paths = [
        chart_ingest(data),
        chart_traversal(data),
        chart_lookup(data),
        chart_aggregation(data),
        chart_mixed(data),
    ]
    print(f"\n  [v] Generated {len(paths)} charts in {OUTPUT_DIR}")
    return paths


if __name__ == "__main__":
    generate_all_charts()
