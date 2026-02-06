from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass

from semantic_diagram.graph import Graph


# =============================================================================
# Layout constants
# =============================================================================

CHAR_WIDTH = 8
PADDING = 32
MIN_WIDTH = 60
NODE_HEIGHT = 40
H_GAP = 80
V_GAP = 30


# =============================================================================
# Data structures
# =============================================================================

@dataclass
class NodeLayout:
    id: str
    x: float
    y: float
    width: float
    height: float


@dataclass
class LayoutResult:
    nodes: dict[str, NodeLayout]


# =============================================================================
# Public API
# =============================================================================

def compute_layout(graph: Graph) -> LayoutResult:
    """Compute x/y/width/height for every node in *graph*.

    Algorithm: layered layout via topological sort.
    - Layer 0 = sources (no incoming edges).
    - Layers increase left-to-right.
    - Within a layer, nodes are spaced vertically.
    - Group members are placed in the same or adjacent layers.
    """
    state = graph.get_state()

    nodes_by_id = {n["id"]: n for n in state["nodes"]}
    if not nodes_by_id:
        return LayoutResult(nodes={})

    # Build adjacency
    successors: dict[str, list[str]] = defaultdict(list)
    in_degree: dict[str, int] = {nid: 0 for nid in nodes_by_id}
    for e in state["edges"]:
        successors[e["source"]].append(e["target"])
        in_degree[e["target"]] = in_degree.get(e["target"], 0) + 1

    # Build group membership map: node_id -> group_id
    group_of: dict[str, str] = {}
    for g in state["groups"]:
        for child in g["children"]:
            group_of[child] = g["id"]

    # --- Layer assignment via BFS topological sort ---
    layer_of: dict[str, int] = {}
    queue: deque[str] = deque()

    for nid, deg in in_degree.items():
        if deg == 0:
            queue.append(nid)
            layer_of[nid] = 0

    while queue:
        nid = queue.popleft()
        for succ in successors[nid]:
            candidate = layer_of[nid] + 1
            # Always take the max layer to honour longest-path layering
            if succ not in layer_of or candidate > layer_of[succ]:
                layer_of[succ] = candidate
            in_degree[succ] -= 1
            if in_degree[succ] == 0:
                queue.append(succ)

    # Disconnected nodes (no edges at all) get layer 0, stacked after sources
    for nid in nodes_by_id:
        if nid not in layer_of:
            layer_of[nid] = 0

    # --- Group clustering: push group members into adjacent layers ---
    # For each group, find the min layer of its members and compress them to
    # occupy consecutive layers starting from that min.
    for g in state["groups"]:
        members = [c for c in g["children"] if c in layer_of]
        if len(members) < 2:
            continue
        member_layers = sorted(set(layer_of[m] for m in members))
        if len(member_layers) <= 1:
            continue
        # Map original layers to consecutive ones starting at the minimum
        remap = {old: member_layers[0] + i for i, old in enumerate(member_layers)}
        for m in members:
            layer_of[m] = remap[layer_of[m]]

    # --- Build layers list ---
    layers: dict[int, list[str]] = defaultdict(list)
    for nid, lay in layer_of.items():
        layers[lay].append(nid)

    # Sort nodes within each layer deterministically (alphabetical by id)
    for lay in layers:
        layers[lay].sort()

    # --- Compute node dimensions ---
    def node_width(nid: str) -> float:
        label = nodes_by_id[nid]["label"]
        return max(len(label) * CHAR_WIDTH + PADDING, MIN_WIDTH)

    def node_height(_nid: str) -> float:
        return NODE_HEIGHT

    # --- Assign positions ---
    result: dict[str, NodeLayout] = {}
    sorted_layers = sorted(layers.keys())

    x_cursor = 0.0
    for layer_idx in sorted_layers:
        members = layers[layer_idx]
        # x position: all nodes in the same layer share the same x
        # use the widest node to advance x_cursor uniformly
        max_w = max(node_width(nid) for nid in members)

        y_cursor = 0.0
        for nid in members:
            w = node_width(nid)
            h = node_height(nid)
            result[nid] = NodeLayout(id=nid, x=x_cursor, y=y_cursor, width=w, height=h)
            y_cursor += h + V_GAP

        x_cursor += max_w + H_GAP

    return LayoutResult(nodes=result)
