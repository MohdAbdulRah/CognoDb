"""
Results Serialisation
======================
Collects benchmark results and writes them to JSON files stored
in the results/ directory.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"


def save_results(platform_name: str, results: dict) -> Path:
    """
    Save benchmark results for a platform to a timestamped JSON file.

    Parameters
    ----------
    platform_name : short slug like "cognodb", "neo4j", etc.
    results       : nested dict of all benchmark metrics.

    Returns
    -------
    Path to the saved JSON file.
    """
    RESULTS_DIR.mkdir(exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filename = f"{platform_name}_{ts}.json"
    filepath = RESULTS_DIR / filename

    payload = {
        "platform": platform_name,
        "timestamp": ts,
        "results": results,
    }

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, default=str)

    print(f"  ✓ Results saved to {filepath}")
    return filepath


def load_results(filepath: Path) -> dict:
    """Load a previously saved results JSON."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def load_all_results() -> list[dict]:
    """Load all result files from the results/ directory."""
    files = sorted(RESULTS_DIR.glob("*.json"))
    all_results = []
    for fp in files:
        all_results.append(load_results(fp))
    return all_results


def merge_latest_per_platform(results_list: list[dict]) -> dict:
    """
    From a list of result dicts, keep only the latest per platform.

    Returns
    -------
    dict keyed by platform name → results dict.
    """
    latest = {}
    for r in results_list:
        platform = r["platform"]
        if platform not in latest or r["timestamp"] > latest[platform]["timestamp"]:
            latest[platform] = r
    return {k: v["results"] for k, v in latest.items()}
