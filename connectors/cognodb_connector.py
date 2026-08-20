"""
CognoDB Cloud Connector
========================
Connects to CognoDB Cloud via the official Neo4j Python driver using
the bolt+s:// protocol with Cypher queries.

Free tier (c0): 0.5 vCPU · 256 MB RAM · 1 GB storage.
"""

import csv
import os
import random
from pathlib import Path

from neo4j import GraphDatabase

from .base import GraphDBConnector


class CognoDBConnector(GraphDBConnector):

    name = "CognoDB Cloud"
    tier_specs = {
        "tier": "c0 (free)",
        "vCPU": "0.5 (burstable)",
        "RAM": "256 MB",
        "storage": "1 GB",
    }

    BATCH_SIZE = 500      # keep batches small for the tiny free tier

    def __init__(self):
        self._driver = None
        self._uri = os.getenv("COGNODB_URI", "")
        self._user = os.getenv("COGNODB_USER", "cognodb")
        self._password = os.getenv("COGNODB_PASSWORD", "")

    # ── lifecycle ────────────────────────────────────────────────

    def connect(self) -> None:
        self._driver = GraphDatabase.driver(
            self._uri, auth=(self._user, self._password)
        )
        # verify connectivity
        self._driver.verify_connectivity()
        print(f"  ✓ Connected to {self.name} at {self._uri}")

    def close(self) -> None:
        if self._driver:
            self._driver.close()
            self._driver = None

    def clear_data(self) -> None:
        with self._driver.session() as session:
            # delete in batches to avoid OOM on tiny instances
            while True:
                result = session.run(
                    "MATCH (n) WITH n LIMIT 5000 DETACH DELETE n RETURN count(*) AS deleted"
                )
                deleted = result.single()["deleted"]
                if deleted == 0:
                    break

    # ── data loading ─────────────────────────────────────────────

    def create_index(self, property_name: str) -> None:
        with self._driver.session() as session:
            session.run(
                f"CREATE INDEX IF NOT EXISTS FOR (p:Person) ON (p.{property_name})"
            )

    def load_nodes(self, csv_path: Path) -> int:
        rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
        count = 0
        with self._driver.session() as session:
            for i in range(0, len(rows), self.BATCH_SIZE):
                batch = rows[i : i + self.BATCH_SIZE]
                params = [
                    {
                        "node_id": int(r["node_id"]),
                        "name": r["name"],
                        "age": int(r["age"]),
                        "category": r["category"],
                    }
                    for r in batch
                ]
                session.run(
                    """UNWIND $batch AS row
                       CREATE (p:Person {
                           node_id:  row.node_id,
                           name:     row.name,
                           age:      row.age,
                           category: row.category
                       })""",
                    batch=params,
                )
                count += len(batch)
        return count

    def load_relationships(self, csv_path: Path) -> int:
        rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
        count = 0
        with self._driver.session() as session:
            for i in range(0, len(rows), self.BATCH_SIZE):
                batch = rows[i : i + self.BATCH_SIZE]
                params = [
                    {
                        "source": int(r["source"]),
                        "target": int(r["target"]),
                        "weight": float(r["weight"]),
                    }
                    for r in batch
                ]
                session.run(
                    """UNWIND $batch AS row
                       MATCH (a:Person {node_id: row.source})
                       MATCH (b:Person {node_id: row.target})
                       CREATE (a)-[:FRIENDS_WITH {weight: row.weight}]->(b)""",
                    batch=params,
                )
                count += len(batch)
        return count

    # ── traversals ───────────────────────────────────────────────

    def traverse(self, start_node_id: int, hops: int) -> int:
        query_map = {
            1: """MATCH (s:Person {node_id: $sid})-[:FRIENDS_WITH]->(n)
                  RETURN count(DISTINCT n) AS cnt""",
            2: """MATCH (s:Person {node_id: $sid})-[:FRIENDS_WITH*1..2]->(n)
                  RETURN count(DISTINCT n) AS cnt""",
            3: """MATCH (s:Person {node_id: $sid})-[:FRIENDS_WITH*1..3]->(n)
                  RETURN count(DISTINCT n) AS cnt""",
        }
        with self._driver.session() as session:
            result = session.run(query_map[hops], sid=start_node_id)
            return result.single()["cnt"]

    # ── lookups ──────────────────────────────────────────────────

    def point_lookup(self, node_id: int) -> dict | None:
        with self._driver.session() as session:
            result = session.run(
                "MATCH (p:Person {node_id: $nid}) RETURN p", nid=node_id
            )
            record = result.single()
            return dict(record["p"]) if record else None

    def filtered_lookup(self, property_name: str, value) -> list[dict]:
        with self._driver.session() as session:
            result = session.run(
                f"MATCH (p:Person) WHERE p.{property_name} = $val RETURN p",
                val=value,
            )
            return [dict(record["p"]) for record in result]

    # ── aggregations ─────────────────────────────────────────────

    def aggregate_count_by(self, group_property: str) -> list[dict]:
        with self._driver.session() as session:
            result = session.run(
                f"""MATCH (p:Person)
                    RETURN p.{group_property} AS grp, count(*) AS cnt
                    ORDER BY cnt DESC"""
            )
            return [{"group": r["grp"], "count": r["cnt"]} for r in result]

    # ── mixed workload ───────────────────────────────────────────

    def write_node(self, properties: dict) -> None:
        with self._driver.session() as session:
            session.run(
                """CREATE (p:Person {
                       node_id:  $node_id,
                       name:     $name,
                       age:      $age,
                       category: $category
                   })""",
                **properties,
            )

    def read_random_node(self) -> dict | None:
        # pick a random node_id in range 0-4038
        nid = random.randint(0, 4038)
        return self.point_lookup(nid)

    # ── footprint ────────────────────────────────────────────────

    def get_footprint(self) -> dict:
        """CognoDB exposes limited metrics via Cypher system calls."""
        info = {"tier_specs": self.tier_specs}
        try:
            with self._driver.session() as session:
                result = session.run(
                    "CALL db.stats.retrieve('GRAPH COUNTS') YIELD data RETURN data"
                )
                for record in result:
                    info["graph_counts"] = record["data"]
        except Exception:
            info["graph_counts"] = "not observable via free tier"
        try:
            with self._driver.session() as session:
                result = session.run(
                    "CALL dbms.queryJmx('org.neo4j:*') YIELD name, attributes RETURN name, attributes"
                )
                store_sizes = {}
                for record in result:
                    if "store.size" in str(record["name"]).lower():
                        store_sizes[record["name"]] = {
                            k: str(v) for k, v in record["attributes"].items()
                        }
                if store_sizes:
                    info["store_sizes"] = store_sizes
        except Exception:
            info["store_sizes"] = "not observable"
        return info
