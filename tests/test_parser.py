from semantic_diagram.graph import Edge, Graph, Group, Node
from semantic_diagram.layout import compute_layout
from semantic_diagram.parser import parse
from semantic_diagram.renderer import render


def _roundtrip(g: Graph) -> Graph:
    """Render graph to excalidraw, then parse it back."""
    layout = compute_layout(g)
    data = render(g, layout)
    return parse(data)


def test_parse_rendered_file_matches_original_graph():
    g = Graph()
    g.add_nodes([Node(id="a", label="A"), Node(id="b", label="B")])
    g.add_edges([Edge(source="a", target="b")])
    parsed = _roundtrip(g)
    state = parsed.get_state()
    assert len(state["nodes"]) == 2
    assert len(state["edges"]) == 1


def test_parse_extracts_node_labels_as_ids():
    g = Graph()
    g.add_nodes([Node(id="auth", label="Auth"), Node(id="db", label="DB")])
    parsed = _roundtrip(g)
    state = parsed.get_state()
    ids = {n["id"] for n in state["nodes"]}
    # Parser uses labels as IDs (since that's what humans see/edit)
    assert "Auth" in ids or "auth" in ids


def test_parse_extracts_arrow_connections():
    g = Graph()
    g.add_nodes([Node(id="a", label="X"), Node(id="b", label="Y")])
    g.add_edges([Edge(source="a", target="b")])
    parsed = _roundtrip(g)
    state = parsed.get_state()
    assert len(state["edges"]) == 1
    edge = state["edges"][0]
    # Edge should connect the two parsed node IDs
    node_ids = {n["id"] for n in state["nodes"]}
    assert edge["source"] in node_ids
    assert edge["target"] in node_ids


def test_parse_extracts_groups_from_frames():
    g = Graph()
    g.add_nodes([Node(id="a", label="A"), Node(id="b", label="B")])
    g.add_groups([Group(id="g1", label="Backend", children=["a", "b"])])
    parsed = _roundtrip(g)
    state = parsed.get_state()
    assert len(state["groups"]) == 1
    assert len(state["groups"][0]["children"]) == 2


def test_parse_handles_unbound_arrows():
    """Arrows not connected to any shape should be skipped."""
    data = {
        "type": "excalidraw",
        "version": 2,
        "elements": [
            {
                "id": "arrow1", "type": "arrow",
                "x": 0, "y": 0, "width": 100, "height": 0,
                "points": [[0, 0], [100, 0]],
                "startBinding": None,
                "endBinding": None,
                "boundElements": [],
            }
        ],
    }
    parsed = parse(data)
    state = parsed.get_state()
    assert len(state["edges"]) == 0


def test_parse_handles_extra_elements():
    """Extra shapes (not connected) should still be parsed as nodes."""
    g = Graph()
    g.add_nodes([Node(id="a", label="A")])
    layout = compute_layout(g)
    data = render(g, layout)
    # Add an extra rectangle manually
    data["elements"].append({
        "id": "extra1", "type": "rectangle",
        "x": 500, "y": 500, "width": 100, "height": 40,
        "boundElements": [{"id": "extra_text", "type": "text"}],
    })
    data["elements"].append({
        "id": "extra_text", "type": "text",
        "x": 500, "y": 500, "width": 100, "height": 40,
        "text": "Extra",
        "containerId": "extra1",
    })
    parsed = parse(data)
    state = parsed.get_state()
    assert len(state["nodes"]) == 2


def test_parse_renamed_node_gets_new_id():
    """If user renames label in Excalidraw, parsed node uses new label as ID."""
    g = Graph()
    g.add_nodes([Node(id="auth", label="Auth")])
    layout = compute_layout(g)
    data = render(g, layout)
    # Simulate user rename: change text element
    for el in data["elements"]:
        if el["type"] == "text" and el.get("text") == "Auth":
            el["text"] = "Auth Layer"
            el["originalText"] = "Auth Layer"
    parsed = parse(data)
    state = parsed.get_state()
    labels = {n["label"] for n in state["nodes"]}
    assert "Auth Layer" in labels


def _two_nodes_with_arrow(start_arrowhead=None, end_arrowhead="arrow"):
    """Helper: two shapes connected by an arrow with configurable arrowheads."""
    return {
        "type": "excalidraw",
        "version": 2,
        "elements": [
            {"id": "s1", "type": "rectangle", "x": 0, "y": 0, "width": 80, "height": 40,
             "boundElements": [{"id": "t1", "type": "text"}, {"id": "arr", "type": "arrow"}]},
            {"id": "t1", "type": "text", "x": 0, "y": 0, "width": 80, "height": 40,
             "text": "A", "containerId": "s1"},
            {"id": "s2", "type": "rectangle", "x": 200, "y": 0, "width": 80, "height": 40,
             "boundElements": [{"id": "t2", "type": "text"}, {"id": "arr", "type": "arrow"}]},
            {"id": "t2", "type": "text", "x": 200, "y": 0, "width": 80, "height": 40,
             "text": "B", "containerId": "s2"},
            {"id": "arr", "type": "arrow", "x": 80, "y": 20, "width": 120, "height": 0,
             "points": [[0, 0], [120, 0]],
             "startBinding": {"elementId": "s1", "focus": 0, "gap": 4, "fixedPoint": None},
             "endBinding": {"elementId": "s2", "focus": 0, "gap": 4, "fixedPoint": None},
             "startArrowhead": start_arrowhead,
             "endArrowhead": end_arrowhead,
             "boundElements": []},
        ],
    }


def test_parse_default_arrow_direction():
    """Default arrow (endArrowhead only): A → B."""
    parsed = parse(_two_nodes_with_arrow(start_arrowhead=None, end_arrowhead="arrow"))
    state = parsed.get_state()
    assert len(state["edges"]) == 1
    assert state["edges"][0]["source"] == "a"
    assert state["edges"][0]["target"] == "b"


def test_parse_reversed_arrow():
    """Arrow with startArrowhead only: edge goes B → A (reversed)."""
    parsed = parse(_two_nodes_with_arrow(start_arrowhead="arrow", end_arrowhead=None))
    state = parsed.get_state()
    assert len(state["edges"]) == 1
    assert state["edges"][0]["source"] == "b"
    assert state["edges"][0]["target"] == "a"


def test_parse_bidirectional_arrow():
    """Arrowheads on both ends: two edges A→B and B→A."""
    parsed = parse(_two_nodes_with_arrow(start_arrowhead="arrow", end_arrowhead="arrow"))
    state = parsed.get_state()
    assert len(state["edges"]) == 2
    edge_pairs = {(e["source"], e["target"]) for e in state["edges"]}
    assert ("a", "b") in edge_pairs
    assert ("b", "a") in edge_pairs


def test_parse_no_arrowheads():
    """No arrowheads (plain line): defaults to start → end."""
    parsed = parse(_two_nodes_with_arrow(start_arrowhead=None, end_arrowhead=None))
    state = parsed.get_state()
    assert len(state["edges"]) == 1
    assert state["edges"][0]["source"] == "a"
    assert state["edges"][0]["target"] == "b"


def test_parse_ignores_decorative_elements():
    """Standalone text (no containerId) should be ignored."""
    data = {
        "type": "excalidraw",
        "version": 2,
        "elements": [
            {
                "id": "text1", "type": "text",
                "x": 0, "y": 0, "width": 50, "height": 20,
                "text": "Just a note",
                "containerId": None,
                "boundElements": [],
            }
        ],
    }
    parsed = parse(data)
    state = parsed.get_state()
    assert len(state["nodes"]) == 0
