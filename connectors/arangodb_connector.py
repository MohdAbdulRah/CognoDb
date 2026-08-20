"""
ArangoDB Connector (Self-Hosted Docker)
========================================
Connects to ArangoDB via the python-arango library using AQL queries.
ArangoDB is a multi-model database with native graph support.

Resource-capped via Docker:
  docker run -d --name arangodb-bench \
    --cpus="0.5" --memory="256m" \
    -p 8529:8529 \
    -e ARANGO_ROOT_PASSWORD=benchpassword \
    arangodb/arangodb:latest

This matches CognoDB free tier: 0.5 vCPU · 256 MB RAM.
"""

import csv
import os
import random
from pathlib import Path

from arango import ArangoClient

from .base import GraphDBConnector


class ArangoDBConnector(GraphDBConnector):

    name = "ArangoDB (Docker)"
    tier_specs = {
        "tier": "Self-hosted, Docker resource-capped",
        "vCPU": "0.5 (--cpus=0.5)",
        "RAM": "256 MB (--memory=256m)",
        "storage": "ephemeral (container)",
    }

    BATCH_SIZE = 500

    # ArangoDB collection names
    NODE_COLLECTION = "persons"
    EDGE_COLLECTION = "friends_with"
    GRAPH_NAME = "social_graph"

    def __init__(self):
        self._client = None
        self._db = None
        self._host = os.getenv("ARANGO_HOST", "http://localhost:8529")
        self._db_name = os.getenv("ARANGO_DB", "benchmark")
        self._user = os.getenv("ARANGO_USER", "root")
        self._password = os.getenv("ARANGO_PASSWORD", "")

    # ── lifecycle ────────────────────────────────────────────────

    def connect(self) -> None:
        self._client = ArangoClient(hosts=self._host)
        sys_db = self._client.db("_system", username=self._user,
                                  password=self._password)
        # ensure our benchmark database exists
        if not sys_db.has_database(self._db_name):
            sys_db.create_database(self._db_name)
        self._db = self._client.db(self._db_name, username=self._user,
                                    password=self._password)
        # ensure collections exist
        if not self._db.has_collection(self.NODE_COLLECTION):
            self._db.create_collection(self.NODE_COLLECTION)
        if not self._db.has_collection(self.EDGE_COLLECTION):
            self._db.create_collection(self.EDGE_COLLECTION, edge=True)
        # ensure graph definition exists
        if not self._db.has_graph(self.GRAPH_NAME):
            self._db.create_graph(
                self.GRAPH_NAME,
                edge_definitions=[{
                    "edge_collection": self.EDGE_COLLECTION,
                    "from_vertex_collections": [self.NODE_COLLECTION],
                    "to_vertex_collections": [self.NODE_COLLECTION],
                }],
            )
        print(f"  ✓ Connected to {self.name} at {self._host}")

    def close(self) -> None:
        self._client = None
        self._db = None

    def clear_data(self) -> None:
        if self._db.has_collection(self.EDGE_COLLECTION):
            self._db.collection(self.EDGE_COLLECTION).truncate()
        if self._db.has_collection(self.NODE_COLLECTION):
            self._db.collection(self.NODE_COLLECTION).truncate()

    # ── data loading ─────────────────────────────────────────────

    def create_index(self, property_name: str) -> None:
        col = self._db.collection(self.NODE_COLLECTION)
        col.add_persistent_index(fields=[property_name], unique=False)

    def load_nodes(self, csv_path: Path) -> int:
        rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
        col = self._db.collection(self.NODE_COLLECTION)
        count = 0
        for i in range(0, len(rows), self.BATCH_SIZE):
            batch = rows[i : i + self.BATCH_SIZE]
            docs = [
                {
                    "_key": r["node_id"],
                    "node_id": int(r["node_id"]),
                    "name": r["name"],
                    "age": int(r["age"]),
                    "category": r["category"],
                }
                for r in batch
            ]
            col.import_bulk(docs, on_duplicate="ignore")
            count += len(batch)
        return count

    def load_relationships(self, csv_path: Path) -> int:
        rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
        col = self._db.collection(self.EDGE_COLLECTION)
        count = 0
        for i in range(0, len(rows), self.BATCH_SIZE):
            batch = rows[i : i + self.BATCH_SIZE]
            docs = [
                {
                    "_from": f"{self.NODE_COLLECTION}/{r['source']}",
                    "_to": f"{self.NODE_COLLECTION}/{r['target']}",
                    "weight": float(r["weight"]),
                }
                for r in batch
            ]
            col.import_bulk(docs)
            count += len(batch)
        return count

    # ── traversals ───────────────────────────────────────────────

    def traverse(self, start_node_id: int, hops: int) -> int:
        query = f"""
            FOR v IN 1..{hops} OUTBOUND '{self.NODE_COLLECTION}/{start_node_id}'
                GRAPH '{self.GRAPH_NAME}'
                OPTIONS {{uniqueVertices: 'global', bfs: true}}
                RETURN DISTINCT v._key
        """
        cursor = self._db.aql.execute(query, count=True)
        results = list(cursor)
        return len(results)

    # ── lookups ──────────────────────────────────────────────────

    def point_lookup(self, node_id: int) -> dict | None:
        try:
            doc = self._db.collection(self.NODE_COLLECTION).get(str(node_id))
            return doc
        except Exception:
            return None

    def filtered_lookup(self, property_name: str, value) -> list[dict]:
        query = f"""
            FOR p IN {self.NODE_COLLECTION}
                FILTER p.{property_name} == @val
                RETURN p
        """
        cursor = self._db.aql.execute(query, bind_vars={"val": value})
        return list(cursor)

    # ── aggregations ─────────────────────────────────────────────

    def aggregate_count_by(self, group_property: str) -> list[dict]:
        query = f"""
            FOR p IN {self.NODE_COLLECTION}
                COLLECT grp = p.{group_property} WITH COUNT INTO cnt
                SORT cnt DESC
                RETURN {{group: grp, count: cnt}}
        """
        cursor = self._db.aql.execute(query)
        return list(cursor)

    # ── mixed workload ───────────────────────────────────────────

    def write_node(self, properties: dict) -> None:
        doc = {
            "_key": str(properties["node_id"]),
            "node_id": properties["node_id"],
            "name": properties["name"],
            "age": properties["age"],
            "category": properties["category"],
        }
        self._db.collection(self.NODE_COLLECTION).insert(doc)

    def read_random_node(self) -> dict | None:
        nid = random.randint(0, 4038)
        return self.point_lookup(nid)

    # ── footprint ────────────────────────────────────────────────

    def get_footprint(self) -> dict:
        info = {"tier_specs": self.tier_specs}
        try:
            col_info = self._db.collection(self.NODE_COLLECTION).statistics()
            edge_info = self._db.collection(self.EDGE_COLLECTION).statistics()
            info["node_collection"] = {
                "count": col_info.get("count"),
                "size_bytes": col_info.get("figures", {}).get("datafiles", {}).get("fileSize"),
            }
            info["edge_collection"] = {
                "count": edge_info.get("count"),
                "size_bytes": edge_info.get("figures", {}).get("datafiles", {}).get("fileSize"),
            }
        except Exception as e:
            info["storage"] = f"partially observable: {e}"
        return info
