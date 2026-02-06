from __future__ import annotations

from dataclasses import dataclass, field

from semantic_diagram.graph import Graph


# =============================================================================
# Semantic Diff
# =============================================================================

@dataclass
class DiffResult:
    """Human-readable semantic diff between two graph states."""

    added_nodes: list[str] = field(default_factory=list)
    removed_nodes: list[str] = field(default_factory=list)
    renamed_nodes: list[tuple[str, str, str]] = field(default_factory=list)  # (id, old_label, new_label)
    type_changes: list[tuple[str, str, str]] = field(default_factory=list)  # (id, old_type, new_type)
    added_edges: list[tuple[str, str]] = field(default_factory=list)  # (source, target)
    removed_edges: list[tuple[str, str]] = field(default_factory=list)
    added_groups: list[str] = field(default_factory=list)
    removed_groups: list[str] = field(default_factory=list)
    group_changes: list[tuple[str, list[str], list[str]]] = field(default_factory=list)  # (id, old_children, new_children)

    def is_empty(self) -> bool:
        return not any([
            self.added_nodes, self.removed_nodes, self.renamed_nodes,
            self.type_changes, self.added_edges, self.removed_edges,
            self.added_groups, self.removed_groups, self.group_changes,
        ])

    def __str__(self) -> str:
        lines = []
        if self.added_nodes:
            lines.append(f"added nodes: {', '.join(self.added_nodes)}")
        if self.removed_nodes:
            lines.append(f"removed nodes: {', '.join(self.removed_nodes)}")
        if self.renamed_nodes:
            for nid, old, new in self.renamed_nodes:
                lines.append(f"renamed: {old} → {new}")
        if self.type_changes:
            for nid, old, new in self.type_changes:
                lines.append(f"type changed: {nid} ({old} → {new})")
        if self.added_edges:
            edges = ", ".join(f"{s}→{t}" for s, t in self.added_edges)
            lines.append(f"added edges: {edges}")
        if self.removed_edges:
            edges = ", ".join(f"{s}→{t}" for s, t in self.removed_edges)
            lines.append(f"removed edges: {edges}")
        if self.added_groups:
            lines.append(f"added groups: {', '.join(self.added_groups)}")
        if self.removed_groups:
            lines.append(f"removed groups: {', '.join(self.removed_groups)}")
        if self.group_changes:
            for gid, old_c, new_c in self.group_changes:
                lines.append(f"group {gid}: members changed")
        return "\n".join(lines) if lines else "no changes"


def semantic_diff(old: Graph, new: Graph) -> DiffResult:
    """Compare two graph states, produce a human-readable semantic diff."""
    old_state = old.get_state()
    new_state = new.get_state()

    result = DiffResult()

    # --- Nodes ---
    old_nodes = {n["id"]: n for n in old_state["nodes"]}
    new_nodes = {n["id"]: n for n in new_state["nodes"]}

    old_ids = set(old_nodes)
    new_ids = set(new_nodes)

    result.added_nodes = sorted(new_ids - old_ids)
    result.removed_nodes = sorted(old_ids - new_ids)

    # Check renamed and type-changed nodes
    for nid in old_ids & new_ids:
        old_n = old_nodes[nid]
        new_n = new_nodes[nid]
        if old_n["label"] != new_n["label"]:
            result.renamed_nodes.append((nid, old_n["label"], new_n["label"]))
        if old_n["type"] != new_n["type"]:
            result.type_changes.append((nid, old_n["type"], new_n["type"]))

    # --- Edges ---
    old_edges = {(e["source"], e["target"]) for e in old_state["edges"]}
    new_edges = {(e["source"], e["target"]) for e in new_state["edges"]}

    result.added_edges = sorted(new_edges - old_edges)
    result.removed_edges = sorted(old_edges - new_edges)

    # --- Groups ---
    old_groups = {g["id"]: g for g in old_state["groups"]}
    new_groups = {g["id"]: g for g in new_state["groups"]}

    old_gids = set(old_groups)
    new_gids = set(new_groups)

    result.added_groups = sorted(new_gids - old_gids)
    result.removed_groups = sorted(old_gids - new_gids)

    for gid in old_gids & new_gids:
        old_children = set(old_groups[gid]["children"])
        new_children = set(new_groups[gid]["children"])
        if old_children != new_children:
            result.group_changes.append((
                gid,
                sorted(old_children),
                sorted(new_children),
            ))

    return result
