"""
Memgraph Connector (Self-Hosted Docker)
========================================
Connects to Memgraph via the Bolt protocol using the Neo4j Python driver
(Memgraph is Bolt-compatible and speaks openCypher).

Resource-capped via Docker:
  docker run -d --name memgraph-bench \
    --cpus="0.5" --memory="256m" \
    -p 7688:7687 \
    memgraph/memgraph:latest \
    --memory-limit=256

This matches CognoDB free tier: 0.5 vCPU · 256 MB RAM.
"""

import csv
import os
import random
from pathlib import Path

from neo4j import GraphDatabase

from .base import GraphDBConnector


class MemgraphConnector(GraphDBConnector):

    name = "Memgraph (Docker)"
    tier_specs = {
        "tier": "Self-hosted, Docker resource-capped",
        "vCPU": "0.5 (--cpus=0.5)",
        "RAM": "256 MB (--memory=256m)",
        "storage": "ephemeral (container)",
    }

    BATCH_SIZE = 500

    def __init__(self):
        self._driver = None
        self._uri = os.getenv("MEMGRAPH_URI", "bolt://localhost:7688")
        self._user = os.getenv("MEMGRAPH_USER", "")
        self._password = os.getenv("MEMGRAPH_PASSWORD", "")

    # ── lifecycle ────────────────────────────────────────────────

    def connect(self) -> None:
        auth = (self._user, self._password) if self._user else None
        self._driver = GraphDatabase.driver(self._uri, auth=auth)
        self._driver.verify_connectivity()
        print(f"  ✓ Connected to {self.name} at {self._uri}")

    def close(self) -> None:
        if self._driver:
            self._driver.close()
            self._driver = None

    def clear_data(self) -> None:
        with self._driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")

    # ── data loading ─────────────────────────────────────────────

    def create_index(self, property_name: str) -> None:
        with self._driver.session() as session:
            session.run(
                f"CREATE INDEX ON :Person({property_name})"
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
        # Memgraph speaks openCypher with BFS/variable-length paths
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
                       node_id: $node_id, name: $name,
                       age: $age, category: $category
                   })""",
                **properties,
            )

    def read_random_node(self) -> dict | None:
        nid = random.randint(0, 4038)
        return self.point_lookup(nid)

    # ── footprint ────────────────────────────────────────────────

    def get_footprint(self) -> dict:
        info = {"tier_specs": self.tier_specs}
        try:
            with self._driver.session() as session:
                result = session.run("SHOW STORAGE INFO")
                storage = {}
                for record in result:
                    storage[record["storage info"]] = record["value"]
                info["storage_info"] = storage if storage else "query returned no rows"
        except Exception:
            info["storage_info"] = "not observable"
        return info
