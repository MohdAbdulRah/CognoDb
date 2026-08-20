"""
Abstract base class for all graph database connectors.

Every connector must implement these methods so the benchmark
harness can treat databases interchangeably.
"""

from abc import ABC, abstractmethod
from pathlib import Path


class GraphDBConnector(ABC):
    """Unified interface for graph database operations."""

    name: str = "base"          # human-readable platform name
    tier_specs: dict = {}       # vCPU, RAM, storage for reporting

    # ── lifecycle ────────────────────────────────────────────────

    @abstractmethod
    def connect(self) -> None:
        """Establish a connection to the database."""

    @abstractmethod
    def close(self) -> None:
        """Close the connection cleanly."""

    @abstractmethod
    def clear_data(self) -> None:
        """Delete all nodes and relationships so we start fresh."""

    # ── data loading ─────────────────────────────────────────────

    @abstractmethod
    def create_index(self, property_name: str) -> None:
        """Create an index on the given node property for lookup benchmarks."""

    @abstractmethod
    def load_nodes(self, csv_path: Path) -> int:
        """
        Bulk-load nodes from a CSV.  Return the count of nodes loaded.
        CSV columns: node_id, name, age, category
        """

    @abstractmethod
    def load_relationships(self, csv_path: Path) -> int:
        """
        Bulk-load relationships from a CSV.  Return count loaded.
        CSV columns: source, target, rel_type, weight
        """

    # ── traversals ───────────────────────────────────────────────

    @abstractmethod
    def traverse(self, start_node_id: int, hops: int) -> int:
        """
        Traverse from *start_node_id* for *hops* levels.
        Return the number of distinct nodes reached.
        """

    # ── lookups ──────────────────────────────────────────────────

    @abstractmethod
    def point_lookup(self, node_id: int) -> dict | None:
        """Fetch a single node by its ID.  Return its properties."""

    @abstractmethod
    def filtered_lookup(self, property_name: str, value) -> list[dict]:
        """Return nodes matching property == value (should use index)."""

    # ── aggregations ─────────────────────────────────────────────

    @abstractmethod
    def aggregate_count_by(self, group_property: str) -> list[dict]:
        """
        COUNT(*) GROUP BY *group_property* over all nodes.
        Return list of {group_property: ..., count: ...}.
        """

    # ── mixed workload helpers ───────────────────────────────────

    @abstractmethod
    def write_node(self, properties: dict) -> None:
        """Insert a single node (used in write portion of mixed workload)."""

    @abstractmethod
    def read_random_node(self) -> dict | None:
        """Read a random node (used in read portion of mixed workload)."""

    # ── footprint ────────────────────────────────────────────────

    @abstractmethod
    def get_footprint(self) -> dict:
        """
        Return whatever resource-usage metrics the platform exposes:
        stored data size, memory usage, instance specs, etc.
        Return {"note": "not observable"} if the platform hides them.
        """
