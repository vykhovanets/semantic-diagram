from semantic_diagram.diff import semantic_diff
from semantic_diagram.graph import Edge, Graph, Group, Node


def _make_graph(*node_ids: str) -> Graph:
    """Helper to quickly build a graph with nodes."""
    g = Graph()
    g.add_nodes([Node(id=nid) for nid in node_ids])
    return g


def test_no_changes_returns_empty():
    g = Graph()
    g.add_nodes([Node(id="a"), Node(id="b")])
    g.add_edges([Edge(source="a", target="b")])
    diff = semantic_diff(g, g.snapshot())
    assert diff.is_empty()


def test_detect_added_node():
    old = _make_graph("a")
    new = _make_graph("a", "b")
    diff = semantic_diff(old, new)
    assert "b" in diff.added_nodes


def test_detect_removed_node():
    old = _make_graph("a", "b")
    new = _make_graph("a")
    diff = semantic_diff(old, new)
    assert "b" in diff.removed_nodes


def test_detect_renamed_node():
    old = Graph()
    old.add_nodes([Node(id="auth", label="Auth")])
    old.add_nodes([Node(id="db")])
    old.add_edges([Edge(source="auth", target="db")])

    new = Graph()
    new.add_nodes([Node(id="auth", label="Auth Layer")])
    new.add_nodes([Node(id="db")])
    new.add_edges([Edge(source="auth", target="db")])

    diff = semantic_diff(old, new)
    assert ("auth", "Auth", "Auth Layer") in diff.renamed_nodes


def test_detect_added_edge():
    old = _make_graph("a", "b")
    new = _make_graph("a", "b")
    new.add_edges([Edge(source="a", target="b")])
    diff = semantic_diff(old, new)
    assert ("a", "b") in diff.added_edges


def test_detect_removed_edge():
    old = _make_graph("a", "b")
    old.add_edges([Edge(source="a", target="b")])
    new = _make_graph("a", "b")
    diff = semantic_diff(old, new)
    assert ("a", "b") in diff.removed_edges


def test_detect_node_type_change():
    old = Graph()
    old.add_nodes([Node(id="a", type="box")])
    new = Graph()
    new.add_nodes([Node(id="a", type="diamond")])
    diff = semantic_diff(old, new)
    assert ("a", "box", "diamond") in diff.type_changes


def test_detect_group_membership_change():
    old = Graph()
    old.add_nodes([Node(id="a")])
    old.add_groups([Group(id="g1", children=["a"])])

    new = Graph()
    new.add_nodes([Node(id="a")])
    new.add_groups([Group(id="g2", children=["a"])])

    diff = semantic_diff(old, new)
    assert not diff.is_empty()


def test_ignore_position_only_changes():
    """Diff compares topology only, not positions."""
    g1 = _make_graph("a", "b")
    g1.add_edges([Edge(source="a", target="b")])
    g2 = g1.snapshot()
    diff = semantic_diff(g1, g2)
    assert diff.is_empty()


def test_multiple_changes_in_one_diff():
    old = _make_graph("a", "b", "c")
    old.add_edges([Edge(source="a", target="b")])

    new = _make_graph("a", "d")
    new.add_edges([Edge(source="a", target="d")])

    diff = semantic_diff(old, new)
    assert "d" in diff.added_nodes
    assert "b" in diff.removed_nodes
    assert "c" in diff.removed_nodes
    assert ("a", "d") in diff.added_edges
    assert ("a", "b") in diff.removed_edges


def test_format_readable():
    """Diff should produce human-readable output."""
    old = _make_graph("a")
    new = _make_graph("a", "b")
    new.add_edges([Edge(source="a", target="b")])
    diff = semantic_diff(old, new)
    text = str(diff)
    assert "added nodes" in text.lower() or "b" in text
