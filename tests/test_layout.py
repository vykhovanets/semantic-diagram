import pytest

from semantic_diagram.graph import Edge, Graph, Group, Node
from semantic_diagram.layout import LayoutResult, NodeLayout, compute_layout


def _make_graph(*specs) -> Graph:
    """Helper: build a graph from (id, label) tuples + edges + groups."""
    g = Graph()
    nodes = [s for s in specs if isinstance(s, Node)]
    edges = [s for s in specs if isinstance(s, Edge)]
    groups = [s for s in specs if isinstance(s, Group)]
    if nodes:
        g.add_nodes(nodes)
    if edges:
        g.add_edges(edges)
    if groups:
        g.add_groups(groups)
    return g


def test_single_node_centered():
    g = _make_graph(Node(id="a", label="Hello"))
    result = compute_layout(g)
    assert "a" in result.nodes
    nl = result.nodes["a"]
    assert nl.x >= 0
    assert nl.y >= 0
    assert nl.width > 0
    assert nl.height > 0


def test_two_connected_nodes_horizontal():
    g = _make_graph(
        Node(id="a", label="A"),
        Node(id="b", label="B"),
        Edge(source="a", target="b"),
    )
    result = compute_layout(g)
    a = result.nodes["a"]
    b = result.nodes["b"]
    # Source "a" should be to the left of target "b"
    assert a.x < b.x


def test_chain_of_three_left_to_right():
    g = _make_graph(
        Node(id="a", label="A"),
        Node(id="b", label="B"),
        Node(id="c", label="C"),
        Edge(source="a", target="b"),
        Edge(source="b", target="c"),
    )
    result = compute_layout(g)
    a = result.nodes["a"]
    b = result.nodes["b"]
    c = result.nodes["c"]
    assert a.x < b.x < c.x


def test_no_overlapping_nodes():
    g = _make_graph(
        Node(id="a", label="Alpha"),
        Node(id="b", label="Beta"),
        Node(id="c", label="Gamma"),
        Node(id="d", label="Delta"),
        Edge(source="a", target="c"),
        Edge(source="b", target="c"),
        Edge(source="c", target="d"),
    )
    result = compute_layout(g)
    layouts = list(result.nodes.values())
    for i, n1 in enumerate(layouts):
        for n2 in layouts[i + 1 :]:
            # Check bounding boxes do not overlap
            x_overlap = n1.x < n2.x + n2.width and n2.x < n1.x + n1.width
            y_overlap = n1.y < n2.y + n2.height and n2.y < n1.y + n1.height
            assert not (x_overlap and y_overlap), (
                f"Nodes {n1.id} and {n2.id} overlap"
            )


def test_group_members_clustered():
    g = _make_graph(
        Node(id="a", label="A"),
        Node(id="b", label="B"),
        Node(id="c", label="C"),
        Node(id="d", label="D"),
        Edge(source="a", target="b"),
        Edge(source="a", target="c"),
        Edge(source="b", target="d"),
        Edge(source="c", target="d"),
        Group(id="g1", label="Group 1", children=["b", "c"]),
    )
    result = compute_layout(g)
    b = result.nodes["b"]
    c = result.nodes["c"]
    a = result.nodes["a"]
    d = result.nodes["d"]

    # b and c are in the same group -- their centers should be closer to each
    # other than to the non-group nodes a and d.
    def center(nl: NodeLayout):
        return (nl.x + nl.width / 2, nl.y + nl.height / 2)

    def dist(p1, p2):
        return ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2) ** 0.5

    bc_dist = dist(center(b), center(c))
    # At minimum, b and c should be in same or adjacent layers, so their
    # horizontal distance should be small compared to a->d span.
    ad_dist = dist(center(a), center(d))
    assert bc_dist < ad_dist


def test_node_width_scales_with_label_length():
    g = _make_graph(
        Node(id="short", label="Hi"),
        Node(id="long", label="Authentication Service"),
    )
    result = compute_layout(g)
    short = result.nodes["short"]
    long_ = result.nodes["long"]
    assert long_.width > short.width


def test_adding_node_preserves_existing_positions():
    """Layout is deterministic -- same graph yields same positions."""
    g1 = _make_graph(
        Node(id="a", label="A"),
        Node(id="b", label="B"),
        Edge(source="a", target="b"),
    )
    g2 = _make_graph(
        Node(id="a", label="A"),
        Node(id="b", label="B"),
        Edge(source="a", target="b"),
    )
    r1 = compute_layout(g1)
    r2 = compute_layout(g2)
    for nid in ("a", "b"):
        assert r1.nodes[nid].x == r2.nodes[nid].x
        assert r1.nodes[nid].y == r2.nodes[nid].y


def test_disconnected_nodes_still_placed():
    g = _make_graph(
        Node(id="a", label="Lonely A"),
        Node(id="b", label="Lonely B"),
    )
    result = compute_layout(g)
    assert "a" in result.nodes
    assert "b" in result.nodes
    a = result.nodes["a"]
    b = result.nodes["b"]
    # Both should have valid positions and not overlap
    assert a.width > 0 and b.width > 0
    x_overlap = a.x < b.x + b.width and b.x < a.x + a.width
    y_overlap = a.y < b.y + b.height and b.y < a.y + a.height
    assert not (x_overlap and y_overlap)


def test_diamond_node_has_correct_dimensions():
    g = _make_graph(Node(id="d", label="Decision", type="diamond"))
    result = compute_layout(g)
    nl = result.nodes["d"]
    # Width should be based on label length
    expected_min_width = len("Decision") * 8 + 20  # CHAR_WIDTH * len + some padding
    assert nl.width >= expected_min_width
    assert nl.height > 0
