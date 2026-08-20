"""
Statistics Utilities
=====================
Computes percentile metrics (p50, p95) along with mean, std, min, max.
"""

import numpy as np


def compute_percentiles(latencies: list[float]) -> dict:
    """
    Given a list of latency samples (in ms), return a summary dict.

    Returns
    -------
    dict with keys: p50, p95, mean, std, min, max, count
    """
    if not latencies:
        return {
            "p50": 0.0, "p95": 0.0, "mean": 0.0,
            "std": 0.0, "min": 0.0, "max": 0.0, "count": 0,
        }

    arr = np.array(latencies, dtype=np.float64)
    return {
        "p50":   round(float(np.percentile(arr, 50)), 3),
        "p95":   round(float(np.percentile(arr, 95)), 3),
        "mean":  round(float(np.mean(arr)), 3),
        "std":   round(float(np.std(arr)), 3),
        "min":   round(float(np.min(arr)), 3),
        "max":   round(float(np.max(arr)), 3),
        "count": len(latencies),
    }
