import json
import tempfile
from pathlib import Path

import pytest

from semantic_diagram.server import DiagramServer


@pytest.fixture
def server():
    return DiagramServer()


def test_create_returns_state(server):
    result = server.create(
        nodes=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
        edges=[{"source": "a", "target": "b"}],
    )
    assert "a" in result
    assert "b" in result


def test_add_node_appears_in_state(server):
    server.create(nodes=[{"id": "a"}])
    server.add(nodes=[{"id": "b"}])
    state = server.state()
    assert "b" in state


def test_add_edge_appears_in_state(server):
    server.create(nodes=[{"id": "a"}, {"id": "b"}])
    server.add(edges=[{"source": "a", "target": "b"}])
    state = server.state()
    assert "a→b" in state or "a->b" in state.lower()


def test_remove_cascades_correctly(server):
    server.create(
        nodes=[{"id": "a"}, {"id": "b"}, {"id": "c"}],
        edges=[{"source": "a", "target": "b"}, {"source": "b", "target": "c"}],
    )
    server.remove(ids=["b"])
    state = server.state()
    assert "b" not in state
    # Edges touching b should be gone
    assert "a→b" not in state and "b→c" not in state


def test_save_creates_valid_file(server):
    server.create(nodes=[{"id": "a", "label": "A"}])
    with tempfile.NamedTemporaryFile(suffix=".excalidraw", delete=False) as f:
        path = f.name
    server.save(path=path)
    data = json.loads(Path(path).read_text())
    assert data["type"] == "excalidraw"
    assert len(data["elements"]) > 0
    Path(path).unlink()


def test_load_restores_graph(server):
    server.create(
        nodes=[{"id": "x", "label": "X"}, {"id": "y", "label": "Y"}],
        edges=[{"source": "x", "target": "y"}],
    )
    with tempfile.NamedTemporaryFile(suffix=".excalidraw", delete=False) as f:
        path = f.name
    server.save(path=path)

    # New server, load the file
    server2 = DiagramServer()
    server2.load(path=path)
    state = server2.state()
    assert len(state) > 0  # should have content
    Path(path).unlink()


def test_diff_after_external_edit(server):
    server.create(nodes=[{"id": "a", "label": "A"}])
    snap = server.snapshot()
    server.add(nodes=[{"id": "b", "label": "B"}])
    diff = server.diff(previous=snap)
    assert "b" in diff.lower()


def test_tool_error_on_invalid_input(server):
    with pytest.raises((ValueError, KeyError)):
        server.add(edges=[{"source": "nonexistent", "target": "also_missing"}])


def test_update_node(server):
    server.create(nodes=[{"id": "a", "label": "Old"}])
    server.update(id="a", label="New")
    state = server.state()
    assert "New" in state
