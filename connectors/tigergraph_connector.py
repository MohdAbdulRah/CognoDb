"""
TigerGraph Connector (Savanna Free Tier)
=========================================
Connects to TigerGraph Savanna's free tier using pyTigerGraph.
TigerGraph uses GSQL as its query language.

Free tier: ~2 vCPU · 8 GB RAM · 50 GB storage (note: this is larger
than CognoDB free tier; we document this discrepancy honestly in the
README as a caveat).
"""

import csv
import os
import random
from pathlib import Path

import pyTigerGraph as tg

from .base import GraphDBConnector


class TigerGraphConnector(GraphDBConnector):

    name = "TigerGraph Savanna"
    tier_specs = {
        "tier": "Savanna Free",
        "vCPU": "~2 (shared)",
        "RAM": "~8 GB",
        "storage": "50 GB",
        "caveat": "TigerGraph free tier has significantly more resources "
                  "than CognoDB c0. This is documented as a methodology caveat.",
    }

    BATCH_SIZE = 500

    def __init__(self):
        self._conn = None
        self._host = os.getenv("TIGERGRAPH_HOST", "")
        self._graph = os.getenv("TIGERGRAPH_GRAPH", "benchmark")
        self._user = os.getenv("TIGERGRAPH_USER", "tigergraph")
        self._password = os.getenv("TIGERGRAPH_PASSWORD", "")
        self._secret = os.getenv("TIGERGRAPH_SECRET", "")

    # ── lifecycle ────────────────────────────────────────────────

    def connect(self) -> None:
        self._conn = tg.TigerGraphConnection(
            host=self._host,
            graphname=self._graph,
            username=self._user,
            password=self._password,
        )
        if self._secret:
            self._conn.getToken(self._secret)
        else:
            try:
                self._conn.getToken()
            except Exception:
                pass  # some setups don't need an explicit token

        # Create schema if needed
        self._ensure_schema()
        print(f"  ✓ Connected to {self.name} at {self._host}")

    def _ensure_schema(self) -> None:
        """Create vertex/edge types if they don't exist."""
        try:
            schema = self._conn.getSchema()
            existing_vtypes = [v["Name"] for v in schema.get("VertexTypes", [])]
            existing_etypes = [e["Name"] for e in schema.get("EdgeTypes", [])]

            needs_change = False
            gsql = ""

            if "Person" not in existing_vtypes:
                gsql += """
                CREATE VERTEX Person (
                    PRIMARY_ID node_id INT,
                    name STRING,
                    age INT,
                    category STRING
                ) WITH STATS="outdegree_by_edgetype"
                """
                needs_change = True

            if "FRIENDS_WITH" not in existing_etypes:
                gsql += """
                CREATE DIRECTED EDGE FRIENDS_WITH (
                    FROM Person, TO Person,
                    weight FLOAT
                )
                """
                needs_change = True

            if needs_change:
                self._conn.gsql(gsql)

            # Ensure the graph uses these types
            try:
                self._conn.gsql(
                    f"CREATE GRAPH {self._graph}(Person, FRIENDS_WITH)"
                )
            except Exception:
                pass  # graph already exists

        except Exception as e:
            print(f"  ⚠ Schema setup note: {e}")

    def close(self) -> None:
        self._conn = None

    def clear_data(self) -> None:
        try:
            self._conn.gsql(
                f'USE GRAPH {self._graph}\n'
                f'RUN LOADING JOB delete_all'
            )
        except Exception:
            pass
        try:
            # Alternative: delete all vertices
            self._conn.delVertices("Person")
        except Exception:
            pass

    # ── data loading ─────────────────────────────────────────────

    def create_index(self, property_name: str) -> None:
        # TigerGraph indexes are created automatically on schema attributes
        # used in WHERE clauses.  We document this in the README.
        pass

    def load_nodes(self, csv_path: Path) -> int:
        rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
        count = 0
        for i in range(0, len(rows), self.BATCH_SIZE):
            batch = rows[i : i + self.BATCH_SIZE]
            vertices = []
            for r in batch:
                vertices.append((
                    int(r["node_id"]),
                    {
                        "name": r["name"],
                        "age": int(r["age"]),
                        "category": r["category"],
                    },
                ))
            # upsertVertices expects: (vertexType, vertexId, attributes)
            for vid, attrs in vertices:
                self._conn.upsertVertex("Person", vid, attrs)
            count += len(batch)
        return count

    def load_relationships(self, csv_path: Path) -> int:
        rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
        count = 0
        for i in range(0, len(rows), self.BATCH_SIZE):
            batch = rows[i : i + self.BATCH_SIZE]
            for r in batch:
                self._conn.upsertEdge(
                    "Person", int(r["source"]),
                    "FRIENDS_WITH",
                    "Person", int(r["target"]),
                    {"weight": float(r["weight"])},
                )
            count += len(batch)
        return count

    # ── traversals ───────────────────────────────────────────────

    def traverse(self, start_node_id: int, hops: int) -> int:
        """
        Use TigerGraph's built-in REST endpoint for k-hop neighbors.
        Falls back to an installed query if available.
        """
        try:
            # Use the builtins endpoint for neighbor sampling
            params = {"source": start_node_id, "source.type": "Person",
                      "depth": hops}
            result = self._conn.runInstalledQuery("kHopNeighbors", params)
            if result and isinstance(result, list):
                return len(result[0].get("neighbors", []))
        except Exception:
            pass

        # Fallback: use REST API for 1-hop, chain for multi-hop
        try:
            neighbors = set()
            current_ids = {start_node_id}
            for _ in range(hops):
                next_ids = set()
                for nid in current_ids:
                    edges = self._conn.getEdges("Person", nid, "FRIENDS_WITH")
                    for e in edges:
                        tid = e.get("to_id") or e.get("target_id")
                        if tid is not None:
                            next_ids.add(int(tid))
                neighbors.update(next_ids)
                current_ids = next_ids
            return len(neighbors)
        except Exception:
            return 0

    # ── lookups ──────────────────────────────────────────────────

    def point_lookup(self, node_id: int) -> dict | None:
        try:
            result = self._conn.getVerticesById("Person", node_id)
            if result:
                return result[0] if isinstance(result, list) else result
        except Exception:
            return None

    def filtered_lookup(self, property_name: str, value) -> list[dict]:
        try:
            result = self._conn.getVertices(
                "Person",
                where=f"{property_name}={value}",
                limit=1000,
            )
            return result if result else []
        except Exception:
            return []

    # ── aggregations ─────────────────────────────────────────────

    def aggregate_count_by(self, group_property: str) -> list[dict]:
        """
        TigerGraph doesn't have a simple GROUP BY via REST.
        We use getVertices and aggregate client-side (documented as caveat).
        """
        try:
            vertices = self._conn.getVertices("Person", limit=100000)
            counts = {}
            for v in vertices:
                attrs = v.get("attributes", v)
                key = attrs.get(group_property, "unknown")
                counts[key] = counts.get(key, 0) + 1
            return [{"group": k, "count": v}
                    for k, v in sorted(counts.items(), key=lambda x: -x[1])]
        except Exception:
            return []

    # ── mixed workload ───────────────────────────────────────────

    def write_node(self, properties: dict) -> None:
        self._conn.upsertVertex(
            "Person", properties["node_id"],
            {
                "name": properties["name"],
                "age": properties["age"],
                "category": properties["category"],
            },
        )

    def read_random_node(self) -> dict | None:
        nid = random.randint(0, 4038)
        return self.point_lookup(nid)

    # ── footprint ────────────────────────────────────────────────

    def get_footprint(self) -> dict:
        info = {"tier_specs": self.tier_specs}
        try:
            stats = self._conn.getStatistics()
            info["statistics"] = stats
        except Exception:
            info["statistics"] = "not observable via free tier REST API"
        return info
