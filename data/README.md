# Dataset

## Source

**SNAP ego-Facebook** social network graph.

- URL: <https://snap.stanford.edu/data/ego-Facebook.html>
- Original: 4,039 nodes · 88,234 undirected edges
- After making edges bidirectional: 4,039 nodes · ~176,468 directed edges

## Preparation

Run:

```bash
python data/download_dataset.py
```

This will:
1. Download `facebook_combined.txt.gz` from SNAP
2. Decompress it
3. Create bidirectional edges and add synthetic properties
4. Export `nodes.csv` and `relationships.csv`

## Schema

### Nodes (`nodes.csv`)

| Column   | Type   | Description                                              |
|----------|--------|----------------------------------------------------------|
| node_id  | int    | Unique user identifier                                   |
| name     | string | Generated username (e.g. `user_42`)                      |
| age      | int    | Random age 18–75 (deterministic seed per node)           |
| category | string | One of 10 categories (technology, sports, music, etc.)   |

### Relationships (`relationships.csv`)

| Column   | Type   | Description                                              |
|----------|--------|----------------------------------------------------------|
| source   | int    | Source node ID                                           |
| target   | int    | Target node ID                                           |
| rel_type | string | Always `FRIENDS_WITH`                                    |
| weight   | float  | Random weight 0.1–1.0 (deterministic seed per edge)     |
