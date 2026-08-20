"""
Dataset Downloader & Preparator
================================
Downloads the SNAP ego-Facebook social network graph and prepares it
for benchmarking across all graph database platforms.

Source : https://snap.stanford.edu/data/ego-Facebook.html
Nodes  : 4,039 users
Edges  : 88,234 undirected friendships  (→ 176,468 directed edges)

After augmentation we add random properties (age, category) to each
node and a weight property to each relationship, producing CSVs that
every connector can ingest.
"""

import os
import csv
import random
import hashlib
import requests
import gzip
import shutil
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
EDGE_URL = "https://snap.stanford.edu/data/facebook_combined.txt.gz"
EDGE_GZ  = DATA_DIR / "facebook_combined.txt.gz"
EDGE_TXT = DATA_DIR / "facebook_combined.txt"
NODES_CSV = DATA_DIR / "nodes.csv"
EDGES_CSV = DATA_DIR / "relationships.csv"

CATEGORIES = ["technology", "sports", "music", "science", "art",
              "politics", "travel", "food", "gaming", "education"]


def download_file(url: str, dest: Path) -> None:
    """Download a file with progress indication."""
    if dest.exists():
        print(f"  [*] Already downloaded: {dest.name}")
        return
    print(f"  [->] Downloading {url} ...")
    resp = requests.get(url, stream=True, timeout=120)
    resp.raise_for_status()
    with open(dest, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)
    print(f"  [v] Saved to {dest.name}")


def decompress_gzip(src: Path, dst: Path) -> None:
    """Decompress a .gz file."""
    if dst.exists():
        print(f"  [*] Already decompressed: {dst.name}")
        return
    print(f"  [->] Decompressing {src.name} ...")
    with gzip.open(src, "rb") as f_in, open(dst, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
    print(f"  [v] Decompressed to {dst.name}")


def load_edges(path: Path) -> list[tuple[int, int]]:
    """Load edge list from SNAP text format (space-separated pairs)."""
    edges = []
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            edges.append((int(parts[0]), int(parts[1])))
    return edges


def prepare_dataset(seed: int = 42) -> dict:
    """
    Download, process and export the dataset as CSV files.

    Returns a dict with dataset statistics.
    """
    random.seed(seed)
    print("\n=== Dataset Preparation ===\n")

    # Step 1: Download
    download_file(EDGE_URL, EDGE_GZ)
    decompress_gzip(EDGE_GZ, EDGE_TXT)

    # Step 2: Load raw edges
    raw_edges = load_edges(EDGE_TXT)
    print(f"  * Raw edges loaded: {len(raw_edges)}")

    # Collect unique node IDs
    node_ids = set()
    for src, dst in raw_edges:
        node_ids.add(src)
        node_ids.add(dst)
    node_ids = sorted(node_ids)
    print(f"  * Unique nodes: {len(node_ids)}")

    # Step 3: Build directed edge set (both directions for undirected graph)
    edge_set = set()
    for src, dst in raw_edges:
        edge_set.add((src, dst))
        edge_set.add((dst, src))       # reciprocal edge
    print(f"  * Directed edges (both directions): {len(edge_set)}")

    # Step 4: Write nodes CSV
    print(f"\n  -> Writing {NODES_CSV.name} ...")
    with open(NODES_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["node_id", "name", "age", "category"])
        for nid in node_ids:
            # Deterministic but varied properties
            rng = random.Random(seed + nid)
            name = f"user_{nid}"
            age = rng.randint(18, 75)
            category = rng.choice(CATEGORIES)
            writer.writerow([nid, name, age, category])
    print(f"  [v] {len(node_ids)} nodes written")

    # Step 5: Write relationships CSV
    print(f"  -> Writing {EDGES_CSV.name} ...")
    sorted_edges = sorted(edge_set)
    with open(EDGES_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["source", "target", "rel_type", "weight"])
        for src, dst in sorted_edges:
            rng = random.Random(seed + src * 10000 + dst)
            weight = round(rng.uniform(0.1, 1.0), 3)
            writer.writerow([src, dst, "FRIENDS_WITH", weight])
    print(f"  [v] {len(sorted_edges)} relationships written")

    stats = {
        "source": "SNAP ego-Facebook (https://snap.stanford.edu/data/ego-Facebook.html)",
        "original_nodes": len(node_ids),
        "original_undirected_edges": len(raw_edges),
        "final_nodes": len(node_ids),
        "final_directed_edges": len(sorted_edges),
        "node_properties": ["node_id (int)", "name (str)", "age (int)", "category (str)"],
        "edge_properties": ["source (int)", "target (int)", "rel_type (str)", "weight (float)"],
    }

    print(f"\n=== Dataset Ready ===")
    print(f"    Nodes: {stats['final_nodes']:,}")
    print(f"    Edges: {stats['final_directed_edges']:,}")
    return stats


if __name__ == "__main__":
    stats = prepare_dataset()
    print(f"\nDataset statistics: {stats}")
