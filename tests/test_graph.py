import pytest

from semantic_diagram.graph import Edge, Graph, Group, Node


def test_create_empty_graph():
    g = Graph()
    state = g.get_state()
    assert state["nodes"] == []
    assert state["edges"] == []
    assert state["groups"] == []


def test_add_single_node():
    g = Graph()
    g.add_nodes([Node(id="a", label="A")])
    state = g.get_state()
    assert len(state["nodes"]) == 1
    assert state["nodes"][0]["id"] == "a"
    assert state["nodes"][0]["label"] == "A"


def test_add_batch_nodes():
    g = Graph()
    g.add_nodes([Node(id="a"), Node(id="b"), Node(id="c")])
    state = g.get_state()
    assert len(state["nodes"]) == 3
    ids = {n["id"] for n in state["nodes"]}
    assert ids == {"a", "b", "c"}


def test_add_edge_between_existing_nodes():
    g = Graph()
    g.add_nodes([Node(id="a"), Node(id="b")])
    g.add_edges([Edge(source="a", target="b")])
    state = g.get_state()
    assert len(state["edges"]) == 1
    assert state["edges"][0]["source"] == "a"
    assert state["edges"][0]["target"] == "b"


def test_add_edge_to_nonexistent_node_raises():
    g = Graph()
    g.add_nodes([Node(id="a")])
    with pytest.raises(ValueError, match="nonexistent"):
        g.add_edges([Edge(source="a", target="missing")])


def test_add_group():
    g = Graph()
    g.add_nodes([Node(id="a"), Node(id="b")])
    g.add_groups([Group(id="g1", label="Group 1", children=["a", "b"])])
    state = g.get_state()
    assert len(state["groups"]) == 1
    assert state["groups"][0]["id"] == "g1"
    assert set(state["groups"][0]["children"]) == {"a", "b"}


def test_remove_node_cascades_edges():
    g = Graph()
    g.add_nodes([Node(id="a"), Node(id="b"), Node(id="c")])
    g.add_edges([Edge(source="a", target="b"), Edge(source="b", target="c")])
    g.remove(["b"])
    state = g.get_state()
    assert len(state["nodes"]) == 2
    assert len(state["edges"]) == 0


def test_remove_edge():
    g = Graph()
    g.add_nodes([Node(id="a"), Node(id="b")])
    g.add_edges([Edge(source="a", target="b", label="link")])
    # Remove by edge id (source->target)
    edge_id = state_edge_id(g, "a", "b")
    g.remove([edge_id])
    state = g.get_state()
    assert len(state["edges"]) == 0
    assert len(state["nodes"]) == 2


def test_update_node_label_keeps_id_stable():
    g = Graph()
    g.add_nodes([Node(id="auth", label="Auth")])
    g.add_nodes([Node(id="db")])
    g.add_edges([Edge(source="auth", target="db")])
    g.update("auth", label="Auth Layer")
    state = g.get_state()
    node = next(n for n in state["nodes"] if n["id"] == "auth")
    assert node["label"] == "Auth Layer"
    assert state["edges"][0]["source"] == "auth"


def test_get_state_returns_compact_topology():
    g = Graph()
    g.add_nodes([Node(id="a", label="A", type="box", style="blue")])
    state = g.get_state()
    node = state["nodes"][0]
    assert "id" in node
    assert "label" in node
    assert "type" in node


def test_snapshot_is_independent_copy():
    g = Graph()
    g.add_nodes([Node(id="a")])
    snap = g.snapshot()
    g.add_nodes([Node(id="b")])
    assert len(snap.get_state()["nodes"]) == 1
    assert len(g.get_state()["nodes"]) == 2


# --- helpers ---

def state_edge_id(g: Graph, source: str, target: str) -> str:
    """Get the edge id for a source->target pair."""
    for eid, edge in g._edges.items():
        if edge.source == source and edge.target == target:
            return eid
    raise ValueError(f"Edge {source}->{target} not found")
