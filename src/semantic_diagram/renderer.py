from __future__ import annotations

import uuid

from semantic_diagram.graph import Graph
from semantic_diagram.layout import LayoutResult


# =============================================================================
# Excalidraw element helpers
# =============================================================================

# Map our node types to Excalidraw element types
NODE_TYPE_MAP = {
    "box": "rectangle",
    "diamond": "diamond",
    "ellipse": "ellipse",
    "cylinder": "rectangle",  # fallback — no native cylinder in Excalidraw
}

ARROW_BINDING_GAP = 4


def _uid() -> str:
    return uuid.uuid4().hex[:20]


def _base_element(
    eid: str, etype: str, x: float, y: float, w: float, h: float,
) -> dict:
    return {
        "id": eid,
        "type": etype,
        "x": x,
        "y": y,
        "width": w,
        "height": h,
        "angle": 0,
        "strokeColor": "#1e1e1e",
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": 2,
        "roughness": 1,
        "opacity": 100,
        "groupIds": [],
        "roundness": {"type": 3},
        "boundElements": [],
        "seed": 1,
        "version": 1,
        "isDeleted": False,
        "link": None,
        "locked": False,
    }


def _text_element(
    eid: str, text: str, x: float, y: float, w: float, h: float,
    container_id: str | None = None,
) -> dict:
    el = _base_element(eid, "text", x, y, w, h)
    el.update({
        "text": text,
        "fontSize": 16,
        "fontFamily": 5,
        "textAlign": "center",
        "verticalAlign": "middle",
        "containerId": container_id,
        "originalText": text,
        "autoResize": True,
        "roundness": None,
    })
    return el


def _arrow_element(
    eid: str, points: list[list[float]],
    x: float, y: float, w: float, h: float,
    start_binding: dict | None, end_binding: dict | None,
) -> dict:
    el = _base_element(eid, "arrow", x, y, w, h)
    el.update({
        "points": points,
        "startBinding": start_binding,
        "endBinding": end_binding,
        "startArrowhead": None,
        "endArrowhead": "arrow",
        "roundness": {"type": 2},
    })
    return el


# =============================================================================
# Render
# =============================================================================

def render(graph: Graph, layout: LayoutResult) -> dict:
    """Render a graph + layout to Excalidraw JSON format."""
    state = graph.get_state()
    elements: list[dict] = []

    # Stable ID mapping: semantic id → excalidraw element id
    node_eid: dict[str, str] = {}
    node_text_eid: dict[str, str] = {}

    # --- Nodes ---
    nodes_by_id = {n["id"]: n for n in state["nodes"]}
    for nid, nl in layout.nodes.items():
        node = nodes_by_id[nid]
        etype = NODE_TYPE_MAP.get(node["type"], "rectangle")

        shape_id = _uid()
        text_id = _uid()
        node_eid[nid] = shape_id
        node_text_eid[nid] = text_id

        # Shape element
        shape = _base_element(shape_id, etype, nl.x, nl.y, nl.width, nl.height)
        shape["boundElements"] = [{"id": text_id, "type": "text"}]

        # Text element (bound to shape)
        text = _text_element(
            text_id, node["label"],
            nl.x, nl.y, nl.width, nl.height,
            container_id=shape_id,
        )

        elements.append(shape)
        elements.append(text)

    # --- Edges ---
    for edge in state["edges"]:
        src_nl = layout.nodes.get(edge["source"])
        tgt_nl = layout.nodes.get(edge["target"])
        if not src_nl or not tgt_nl:
            continue

        arrow_id = _uid()

        # Arrow from right edge of source to left edge of target
        sx = src_nl.x + src_nl.width
        sy = src_nl.y + src_nl.height / 2
        tx = tgt_nl.x
        ty = tgt_nl.y + tgt_nl.height / 2

        ax = sx
        ay = sy
        points = [[0, 0], [tx - sx, ty - sy]]
        aw = abs(tx - sx)
        ah = abs(ty - sy)

        start_bind = {
            "elementId": node_eid[edge["source"]],
            "focus": 0,
            "gap": ARROW_BINDING_GAP,
            "fixedPoint": None,
        }
        end_bind = {
            "elementId": node_eid[edge["target"]],
            "focus": 0,
            "gap": ARROW_BINDING_GAP,
            "fixedPoint": None,
        }

        arrow = _arrow_element(
            arrow_id, points, ax, ay, aw, ah, start_bind, end_bind,
        )

        # Add arrow to bound elements of source and target shapes
        src_shape = next(e for e in elements if e["id"] == node_eid[edge["source"]])
        tgt_shape = next(e for e in elements if e["id"] == node_eid[edge["target"]])
        src_shape["boundElements"].append({"id": arrow_id, "type": "arrow"})
        tgt_shape["boundElements"].append({"id": arrow_id, "type": "arrow"})

        elements.append(arrow)

        # Edge label (if present)
        if edge.get("label"):
            label_id = _uid()
            mid_x = ax + (tx - sx) / 2
            mid_y = ay + (ty - sy) / 2
            lw = len(edge["label"]) * 8 + 16
            lh = 20

            label_el = _text_element(
                label_id, edge["label"],
                mid_x - lw / 2, mid_y - lh / 2, lw, lh,
                container_id=arrow_id,
            )
            arrow["boundElements"].append({"id": label_id, "type": "text"})
            elements.append(label_el)

    # --- Groups (frames) ---
    for group in state["groups"]:
        children_layouts = [
            layout.nodes[c] for c in group["children"] if c in layout.nodes
        ]
        if not children_layouts:
            continue

        frame_id = _uid()
        padding = 20

        min_x = min(c.x for c in children_layouts) - padding
        min_y = min(c.y for c in children_layouts) - padding
        max_x = max(c.x + c.width for c in children_layouts) + padding
        max_y = max(c.y + c.height for c in children_layouts) + padding

        frame = _base_element(
            frame_id, "frame", min_x, min_y, max_x - min_x, max_y - min_y,
        )
        frame["name"] = group.get("label", group["id"])
        frame["roundness"] = None

        # Set frameId on child shapes
        for child_id in group["children"]:
            if child_id in node_eid:
                shape = next(
                    (e for e in elements if e["id"] == node_eid[child_id]), None
                )
                if shape:
                    shape["frameId"] = frame_id

        elements.append(frame)

    return {
        "type": "excalidraw",
        "version": 2,
        "source": "semantic-diagram",
        "elements": elements,
        "appState": {"gridSize": None},
        "files": {},
    }
