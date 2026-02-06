from __future__ import annotations

from semantic_diagram.graph import Edge, Graph, Group, Node


# =============================================================================
# Excalidraw → Semantic Graph
# =============================================================================

# Shape types we recognize as nodes
SHAPE_TYPES = {"rectangle", "diamond", "ellipse"}

# Reverse map: excalidraw type → our node type
EXCALIDRAW_TO_NODE_TYPE = {
    "rectangle": "box",
    "diamond": "diamond",
    "ellipse": "ellipse",
}


def parse(data: dict) -> Graph:
    """Parse Excalidraw JSON data into a semantic Graph."""
    elements = data.get("elements", [])
    by_id = {e["id"]: e for e in elements}

    graph = Graph()

    # STEP 1: Find shape elements → nodes
    # Build mapping from excalidraw shape id → semantic node id
    shape_to_node: dict[str, str] = {}

    for el in elements:
        if el["type"] not in SHAPE_TYPES:
            continue

        # Find bound text to get the label
        label = _find_bound_text(el, by_id)
        if label is None:
            label = el["id"]  # fallback: use element id

        # Use label as the semantic node ID (what humans see)
        node_id = _sanitize_id(label)
        node_type = EXCALIDRAW_TO_NODE_TYPE.get(el["type"], "box")

        shape_to_node[el["id"]] = node_id
        graph.add_nodes([Node(id=node_id, label=label, type=node_type)])

    # STEP 2: Build frame → group ID mapping (needed before edge resolution)
    frame_to_group: dict[str, str] = {}
    frame_labels: dict[str, str] = {}
    for el in elements:
        if el["type"] == "frame":
            label = el.get("name", el["id"])
            frame_to_group[el["id"]] = _sanitize_id(label)
            frame_labels[el["id"]] = label

    # STEP 3: Find arrows → edges
    # Resolve arrow bindings against shapes AND frames
    def _resolve_binding(element_id: str) -> str | None:
        if element_id in shape_to_node:
            return shape_to_node[element_id]
        if element_id in frame_to_group:
            return frame_to_group[element_id]
        return None

    # Collect frames used as arrow endpoints — they need to be nodes too
    frames_as_nodes: set[str] = set()

    for el in elements:
        if el["type"] != "arrow":
            continue

        start = el.get("startBinding")
        end = el.get("endBinding")
        if not start or not end:
            continue

        src_id = start.get("elementId", "")
        tgt_id = end.get("elementId", "")
        src_node = _resolve_binding(src_id)
        tgt_node = _resolve_binding(tgt_id)
        if not src_node or not tgt_node:
            continue

        # Register frames as nodes so edges can reference them
        for eid in (src_id, tgt_id):
            if eid in frame_to_group and eid not in frames_as_nodes:
                frames_as_nodes.add(eid)
                gid = frame_to_group[eid]
                graph.add_nodes([Node(id=gid, label=frame_labels[eid])])

        edge_label = _find_bound_text(el, by_id) or ""

        # Determine direction from arrowheads, not binding order
        start_head = el.get("startArrowhead")
        end_head = el.get("endArrowhead")

        if start_head and end_head:
            # Bidirectional — two edges
            graph.add_edges([Edge(source=src_node, target=tgt_node, label=edge_label)])
            graph.add_edges([Edge(source=tgt_node, target=src_node, label=edge_label)])
        elif start_head and not end_head:
            # Reversed — arrowhead at start means target → source
            graph.add_edges([Edge(source=tgt_node, target=src_node, label=edge_label)])
        else:
            # Default (end_head or no arrowheads) — start → end
            graph.add_edges([Edge(source=src_node, target=tgt_node, label=edge_label)])

    # STEP 4: Find frames → groups
    frame_children: dict[str, list[str]] = {}

    for el in elements:
        if el["type"] == "frame":
            frame_children[el["id"]] = []

    # Shapes that have frameId belong to that frame
    for el in elements:
        frame_id = el.get("frameId")
        if frame_id and frame_id in frame_children and el["id"] in shape_to_node:
            frame_children[frame_id].append(shape_to_node[el["id"]])

    for frame_id, children in frame_children.items():
        if children:
            group_id = _sanitize_id(frame_labels[frame_id])
            graph.add_groups([
                Group(id=group_id, label=frame_labels[frame_id], children=children)
            ])

    return graph


def _find_bound_text(element: dict, by_id: dict) -> str | None:
    """Find the text content of a text element bound to this element."""
    for bound in element.get("boundElements") or []:
        if bound.get("type") == "text":
            text_el = by_id.get(bound["id"])
            if text_el and text_el["type"] == "text":
                return text_el.get("text", "")
    return None


def _sanitize_id(label: str) -> str:
    """Convert a label to a usable ID (lowercase, spaces to underscores)."""
    return label.split("\n")[0].strip().lower().replace(" ", "_")
