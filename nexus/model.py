"""Core data model: assets (nodes) and dependencies (edges)."""

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

RESOURCES = {"power", "water", "data"}
FORMAT_VERSION = 1  # of saved network files

KINDS = {  # asset type -> sector it belongs to
    "power_plant": "power",
    "substation": "power",
    "treatment_plant": "water",
    "pump": "water",
    "exchange": "telecom",
    "cell_tower": "telecom",
    "hospital": "service",
    "fire_station": "service",
}


class LoopError(ValueError):
    """A dependency would make an asset supply itself through others."""


@dataclass
class Node:
    id: str
    kind: str            # e.g. "substation", "pump", "hospital"
    sector: str          # "power", "water", "telecom" or "service"
    backup_hours: int = 0  # how long it survives without incoming power
    extra_capacity: float = 0.0  # added by upgrades, 0.5 = +50%
    # Per resource, in abstract units. Missing entries use the defaults:
    demand: dict[str, float] = field(default_factory=dict)    # needs 1 unit
    capacity: dict[str, float] = field(default_factory=dict)  # load + margin

    def __post_init__(self) -> None:
        if KINDS.get(self.kind) != self.sector:
            raise ValueError(f"{self.id}: unknown kind/sector {self.kind!r}/{self.sector!r}")
        if not isinstance(self.backup_hours, int) or self.backup_hours < 0:
            raise ValueError(f"{self.id}: backup_hours must be a whole number >= 0")
        if not (math.isfinite(self.extra_capacity) and self.extra_capacity >= 0):
            raise ValueError(f"{self.id}: extra_capacity must be >= 0")
        for name, values in (("demand", self.demand), ("capacity", self.capacity)):
            for resource, value in values.items():
                if resource not in RESOURCES or not (math.isfinite(value) and value >= 0):
                    raise ValueError(f"{self.id}: bad {name} {resource!r}: {value}")


@dataclass
class Edge:
    supplier: str
    consumer: str
    carries: str         # "power", "water" or "data"


@dataclass
class City:
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)

    def add_node(self, node: Node) -> None:
        if node.id in self.nodes:
            raise ValueError(f"duplicate node id: {node.id}")
        self.nodes[node.id] = node

    def connect(self, supplier: str, consumer: str, carries: str) -> None:
        for node_id in (supplier, consumer):
            if node_id not in self.nodes:
                raise ValueError(f"unknown node: {node_id}")
        if supplier == consumer:
            raise ValueError(f"node cannot supply itself: {supplier}")
        if carries not in RESOURCES:
            raise ValueError(f"unknown resource: {carries}")
        edge = Edge(supplier, consumer, carries)
        if edge in self.edges:
            raise ValueError(f"duplicate edge: {edge}")
        if self.depends_on(supplier, consumer, carries):
            raise LoopError(f"{carries} loop: {supplier} already relies on {consumer}")
        self.edges.append(edge)

    def depends_on(self, asset: str, other: str, carries: str) -> bool:
        """Does `asset` get this resource from `other`, directly or indirectly?"""
        seen, stack = set(), [asset]
        while stack:
            for supplier in self.suppliers(stack.pop(), carries):
                if supplier == other:
                    return True
                if supplier not in seen:
                    seen.add(supplier)
                    stack.append(supplier)
        return False

    def suppliers(self, node_id: str, carries: str) -> list[str]:
        return [e.supplier for e in self.edges
                if e.consumer == node_id and e.carries == carries]

    def to_dict(self) -> dict:
        return {
            "version": FORMAT_VERSION,
            "nodes": [asdict(n) for n in self.nodes.values()],
            "edges": [asdict(e) for e in self.edges],
        }

    def save(self, path: str | Path) -> None:
        data = self.to_dict()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    @classmethod
    def from_dict(cls, data: dict) -> "City":
        version = data.get("version", FORMAT_VERSION)
        if version != FORMAT_VERSION:
            raise ValueError(f"unsupported file version: {version}")
        city = cls()
        try:
            for n in data["nodes"]:
                city.add_node(Node(**n))
            for e in data["edges"]:
                city.connect(**e)
        except (KeyError, TypeError, AttributeError) as error:
            raise ValueError(f"badly formed network: {error!r}") from error
        if not city.nodes:
            raise ValueError("network has no assets")
        return city

    @classmethod
    def load(cls, path: str | Path) -> "City":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
