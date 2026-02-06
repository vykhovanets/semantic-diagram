import json

from semantic_diagram.graph import Edge, Graph, Group, Node
from semantic_diagram.layout import compute_layout
from semantic_diagram.renderer import render


def _simple_graph() -> Graph:
    g = Graph()
    g.add_nodes([Node(id="a", label="A"), Node(id="b", label="B")])
    g.add_edges([Edge(source="a", target="b", label="link")])
    return g


def _render_elements(g: Graph) -> list[dict]:
    layout = compute_layout(g)
    data = render(g, layout)
    return data["elements"]


def test_render_empty_graph_produces_valid_file():
    g = Graph()
    layout = compute_layout(g)
    data = render(g, layout)
    assert "type" in data
    assert data["type"] == "excalidraw"
    assert "elements" in data
    assert isinstance(data["elements"], list)
    assert len(data["elements"]) == 0


def test_render_single_node_has_rectangle_element():
    g = Graph()
    g.add_nodes([Node(id="a", label="A")])
    elements = _render_elements(g)
    rects = [e for e in elements if e["type"] == "rectangle"]
    assert len(rects) == 1


def test_render_node_label_is_bound_text_element():
    g = Graph()
    g.add_nodes([Node(id="a", label="A")])
    elements = _render_elements(g)
    texts = [e for e in elements if e["type"] == "text"]
    assert len(texts) == 1
    assert texts[0]["text"] == "A"
    # Text should reference the rectangle
    assert texts[0]["containerId"] is not None
    # Rectangle should reference the text in boundElements
    rects = [e for e in elements if e["type"] == "rectangle"]
    bound_ids = [b["id"] for b in rects[0].get("boundElements", [])]
    assert texts[0]["id"] in bound_ids


def test_render_edge_has_arrow_with_bindings():
    g = _simple_graph()
    elements = _render_elements(g)
    arrows = [e for e in elements if e["type"] == "arrow"]
    assert len(arrows) == 1
    arrow = arrows[0]
    assert arrow["startBinding"] is not None
    assert arrow["endBinding"] is not None


def test_render_edge_label_present():
    g = _simple_graph()
    elements = _render_elements(g)
    # Edge label "link" should appear as bound text on the arrow
    arrows = [e for e in elements if e["type"] == "arrow"]
    arrow = arrows[0]
    bound_ids = {b["id"] for b in arrow.get("boundElements", [])}
    texts = [e for e in elements if e["type"] == "text" and e["id"] in bound_ids]
    assert len(texts) == 1
    assert texts[0]["text"] == "link"


def test_render_group_creates_frame():
    g = Graph()
    g.add_nodes([Node(id="a"), Node(id="b")])
    g.add_groups([Group(id="g1", label="Backend", children=["a", "b"])])
    elements = _render_elements(g)
    frames = [e for e in elements if e["type"] == "frame"]
    assert len(frames) == 1
    assert frames[0].get("name") == "Backend"


def test_render_diamond_node_uses_diamond_type():
    g = Graph()
    g.add_nodes([Node(id="d", label="Decision", type="diamond")])
    elements = _render_elements(g)
    diamonds = [e for e in elements if e["type"] == "diamond"]
    assert len(diamonds) == 1


def test_all_elements_have_required_fields():
    g = _simple_graph()
    elements = _render_elements(g)
    required = {"id", "type", "x", "y", "width", "height"}
    for el in elements:
        for field in required:
            assert field in el, f"Element {el.get('id', '?')} missing '{field}'"


def test_bidirectional_bound_elements_consistent():
    """If A lists B in boundElements, B must reference A (containerId or binding)."""
    g = _simple_graph()
    elements = _render_elements(g)
    by_id = {e["id"]: e for e in elements}

    for el in elements:
        for bound in el.get("boundElements", []):
            bound_el = by_id.get(bound["id"])
            assert bound_el is not None, f"boundElement {bound['id']} not found"
            # The bound element should reference back
            refs_back = (
                bound_el.get("containerId") == el["id"]
                or (bound_el.get("startBinding") or {}).get("elementId") == el["id"]
                or (bound_el.get("endBinding") or {}).get("elementId") == el["id"]
            )
            assert refs_back, (
                f"Element {bound_el['id']} listed in boundElements of {el['id']} "
                f"but doesn't reference back"
            )


def test_render_produces_valid_json():
    """Rendered output should be serializable to JSON."""
    g = _simple_graph()
    layout = compute_layout(g)
    data = render(g, layout)
    json_str = json.dumps(data)
    reparsed = json.loads(json_str)
    assert reparsed["type"] == "excalidraw"
