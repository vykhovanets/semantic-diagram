from __future__ import annotations

import json
from pathlib import Path

from semantic_diagram.diff import DiffResult, semantic_diff
from semantic_diagram.graph import Edge, Graph, Group, Node
from semantic_diagram.layout import compute_layout
from semantic_diagram.parser import parse
from semantic_diagram.renderer import render


# =============================================================================
# Diagram Server (business logic, no MCP transport yet)
# =============================================================================

class DiagramServer:
    """Manages a semantic graph with layout, render, parse, and diff."""

    def __init__(self):
        self._graph = Graph()
        self._last_snapshot: Graph | None = None

    def create(
        self,
        nodes: list[dict] | None = None,
        edges: list[dict] | None = None,
        groups: list[dict] | None = None,
    ) -> str:
        """Create a new diagram (replaces current)."""
        self._graph = Graph()
        self._add_raw(nodes, edges, groups)
        self._last_snapshot = self._graph.snapshot()
        return self.state()

    def add(
        self,
        nodes: list[dict] | None = None,
        edges: list[dict] | None = None,
        groups: list[dict] | None = None,
    ) -> str:
        """Add elements to current diagram."""
        self._add_raw(nodes, edges, groups)
        return self.state()

    def update(self, id: str, **changes) -> str:
        """Update a single element."""
        self._graph.update(id, **changes)
        return self.state()

    def remove(self, ids: list[str]) -> str:
        """Remove elements by id."""
        self._graph.remove(ids)
        return self.state()

    def state(self) -> str:
        """Return compact topology as text."""
        s = self._graph.get_state()
        lines = []

        if s["nodes"]:
            node_strs = []
            for n in s["nodes"]:
                label_part = f" ({n['label']})" if n["label"] != n["id"] else ""
                type_part = f" [{n['type']}]" if n["type"] != "box" else ""
                node_strs.append(f"{n['id']}{label_part}{type_part}")
            lines.append(f"nodes: {', '.join(node_strs)}")

        if s["edges"]:
            edge_strs = []
            for e in s["edges"]:
                label_part = f" ({e['label']})" if e["label"] else ""
                edge_strs.append(f"{e['source']}→{e['target']}{label_part}")
            lines.append(f"edges: {', '.join(edge_strs)}")

        if s["groups"]:
            group_strs = []
            for g in s["groups"]:
                group_strs.append(f"{g['id']}[{', '.join(g['children'])}]")
            lines.append(f"groups: {', '.join(group_strs)}")

        return "\n".join(lines)

    def save(self, path: str) -> str:
        """Render to .excalidraw and write to disk."""
        layout = compute_layout(self._graph)
        data = render(self._graph, layout)
        Path(path).write_text(json.dumps(data, indent=2))
        self._last_snapshot = self._graph.snapshot()
        return f"saved: {path}"

    def load(self, path: str) -> str:
        """Read .excalidraw file, extract topology."""
        data = json.loads(Path(path).read_text())
        self._graph = parse(data)
        self._last_snapshot = self._graph.snapshot()
        return self.state()

    def diff(self, path: str | None = None, previous: Graph | None = None) -> str:
        """Semantic diff. If path given, reload file, diff, and accept as new baseline."""
        if path:
            data = json.loads(Path(path).read_text())
            file_graph = parse(data)
            result = semantic_diff(self._graph, file_graph)
            # Auto-accept: file becomes the new baseline
            self._graph = file_graph
            self._last_snapshot = file_graph.snapshot()
            return str(result)
        old = previous or self._last_snapshot
        if old is None:
            return "no previous state to diff against"
        result = semantic_diff(old, self._graph)
        return str(result)

    def snapshot(self) -> Graph:
        """Return current graph snapshot for external diffing."""
        return self._graph.snapshot()

    # --- internal ---

    def _add_raw(
        self,
        nodes: list[dict] | None,
        edges: list[dict] | None,
        groups: list[dict] | None,
    ) -> None:
        if nodes:
            self._graph.add_nodes([
                Node(
                    id=n["id"],
                    label=n.get("label", n["id"]),
                    content=n.get("content", ""),
                    type=n.get("type", "box"),
                    style=n.get("style", ""),
                )
                for n in nodes
            ])
        if edges:
            self._graph.add_edges([
                Edge(
                    source=e["source"],
                    target=e["target"],
                    label=e.get("label", ""),
                    style=e.get("style", "solid"),
                )
                for e in edges
            ])
        if groups:
            self._graph.add_groups([
                Group(
                    id=g["id"],
                    label=g.get("label", g["id"]),
                    children=g.get("children", []),
                )
                for g in groups
            ])
