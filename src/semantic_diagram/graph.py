from __future__ import annotations

import copy
from dataclasses import dataclass, field


# =============================================================================
# Data Model
# =============================================================================

@dataclass
class Node:
    id: str
    label: str = ""
    content: str = ""
    type: str = "box"
    style: str = ""

    def __post_init__(self):
        if not self.label:
            self.label = self.id


@dataclass
class Edge:
    source: str
    target: str
    label: str = ""
    style: str = "solid"


@dataclass
class Group:
    id: str
    label: str = ""
    children: list[str] = field(default_factory=list)


# =============================================================================
# Graph
# =============================================================================

class Graph:
    """Pure semantic graph — nodes, edges, groups. No layout concerns."""

    def __init__(self):
        self._nodes: dict[str, Node] = {}
        self._edges: dict[str, Edge] = {}
        self._groups: dict[str, Group] = {}

    def add_nodes(self, nodes: list[Node]) -> None:
        for node in nodes:
            self._nodes[node.id] = node

    def add_edges(self, edges: list[Edge]) -> None:
        for edge in edges:
            missing = []
            if edge.source not in self._nodes:
                missing.append(edge.source)
            if edge.target not in self._nodes:
                missing.append(edge.target)
            if missing:
                raise ValueError(
                    f"Edge references nonexistent node(s): {', '.join(missing)}"
                )
            eid = self._edge_id(edge)
            self._edges[eid] = edge

    def add_groups(self, groups: list[Group]) -> None:
        for group in groups:
            self._groups[group.id] = group

    def remove(self, ids: list[str]) -> None:
        """Remove nodes, edges, or groups by id. Removing a node cascades to its edges."""
        for rid in ids:
            if rid in self._nodes:
                del self._nodes[rid]
                # Cascade: remove edges touching this node
                to_remove = [
                    eid for eid, e in self._edges.items()
                    if e.source == rid or e.target == rid
                ]
                for eid in to_remove:
                    del self._edges[eid]
                # Remove from groups
                for group in self._groups.values():
                    if rid in group.children:
                        group.children.remove(rid)
            elif rid in self._edges:
                del self._edges[rid]
            elif rid in self._groups:
                del self._groups[rid]

    def update(self, id: str, **changes) -> None:
        """Update properties of a node, edge, or group."""
        if id in self._nodes:
            node = self._nodes[id]
            for key, value in changes.items():
                if hasattr(node, key) and key != "id":
                    setattr(node, key, value)
        elif id in self._edges:
            edge = self._edges[id]
            for key, value in changes.items():
                if hasattr(edge, key) and key not in ("source", "target"):
                    setattr(edge, key, value)
        elif id in self._groups:
            group = self._groups[id]
            for key, value in changes.items():
                if hasattr(group, key) and key != "id":
                    setattr(group, key, value)
        else:
            raise ValueError(f"No element with id: {id}")

    def get_state(self) -> dict:
        """Compact topology representation."""
        return {
            "nodes": [
                {"id": n.id, "label": n.label, "type": n.type, "style": n.style}
                for n in self._nodes.values()
            ],
            "edges": [
                {"source": e.source, "target": e.target, "label": e.label, "style": e.style}
                for e in self._edges.values()
            ],
            "groups": [
                {"id": g.id, "label": g.label, "children": list(g.children)}
                for g in self._groups.values()
            ],
        }

    def snapshot(self) -> Graph:
        """Return an independent deep copy for diffing."""
        return copy.deepcopy(self)

    # --- internal ---

    @staticmethod
    def _edge_id(edge: Edge) -> str:
        return f"{edge.source}->{edge.target}"
