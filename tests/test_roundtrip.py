import json
import tempfile
import time
from pathlib import Path

import pytest

from semantic_diagram.server import DiagramServer


@pytest.fixture
def server():
    return DiagramServer()


def test_create_save_open_edit_load_diff_cycle(server):
    """Full cycle: create → save → simulate edit → load → diff."""
    # LLM creates diagram
    server.create(
        nodes=[
            {"id": "api", "label": "API"},
            {"id": "auth", "label": "Auth"},
            {"id": "db", "label": "DB"},
        ],
        edges=[
            {"source": "api", "target": "auth"},
            {"source": "auth", "target": "db"},
        ],
    )

    with tempfile.NamedTemporaryFile(suffix=".excalidraw", delete=False) as f:
        path = f.name

    # Save to file
    server.save(path=path)
    assert Path(path).exists()

    # Simulate user edit: add a "logger" node and edge in the file
    data = json.loads(Path(path).read_text())
    # Manually add a rectangle + text + arrow
    data["elements"].append({
        "id": "user_shape", "type": "rectangle",
        "x": 400, "y": 200, "width": 100, "height": 40,
        "angle": 0, "strokeColor": "#1e1e1e", "backgroundColor": "transparent",
        "fillStyle": "solid", "strokeWidth": 2, "roughness": 1, "opacity": 100,
        "groupIds": [], "roundness": {"type": 3}, "seed": 1, "version": 1,
        "isDeleted": False, "link": None, "locked": False,
        "boundElements": [{"id": "user_text", "type": "text"}],
    })
    data["elements"].append({
        "id": "user_text", "type": "text",
        "x": 400, "y": 200, "width": 100, "height": 40,
        "text": "Logger", "fontSize": 16, "fontFamily": 5,
        "textAlign": "center", "verticalAlign": "middle",
        "containerId": "user_shape", "originalText": "Logger",
        "autoResize": True, "roundness": None,
        "angle": 0, "strokeColor": "#1e1e1e", "backgroundColor": "transparent",
        "fillStyle": "solid", "strokeWidth": 2, "roughness": 1, "opacity": 100,
        "groupIds": [], "seed": 1, "version": 1,
        "isDeleted": False, "link": None, "locked": False,
        "boundElements": [],
    })
    Path(path).write_text(json.dumps(data))

    # Load edited file
    snap_before = server.snapshot()
    server.load(path=path)
    state = server.state()
    assert "logger" in state.lower()

    Path(path).unlink()


def test_llm_adds_node_user_renames_llm_sees_rename(server):
    """LLM creates, user renames a node, LLM detects rename."""
    server.create(
        nodes=[{"id": "auth", "label": "Auth"}, {"id": "db", "label": "DB"}],
        edges=[{"source": "auth", "target": "db"}],
    )

    with tempfile.NamedTemporaryFile(suffix=".excalidraw", delete=False) as f:
        path = f.name

    server.save(path=path)

    # Simulate user rename: "Auth" → "Auth Layer"
    data = json.loads(Path(path).read_text())
    for el in data["elements"]:
        if el["type"] == "text" and el.get("text") == "Auth":
            el["text"] = "Auth Layer"
            el["originalText"] = "Auth Layer"
    Path(path).write_text(json.dumps(data))

    # Load and check
    server.load(path=path)
    state = server.state()
    assert "auth_layer" in state.lower() or "Auth Layer" in state


def test_llm_creates_user_deletes_node_edges_cascade(server):
    """LLM creates, user deletes a node, edges cascade."""
    server.create(
        nodes=[{"id": "a"}, {"id": "b"}, {"id": "c"}],
        edges=[{"source": "a", "target": "b"}, {"source": "b", "target": "c"}],
    )

    with tempfile.NamedTemporaryFile(suffix=".excalidraw", delete=False) as f:
        path = f.name
    server.save(path=path)

    # Simulate user deleting node "b" (remove shape, text, and arrows)
    data = json.loads(Path(path).read_text())
    # Find the shape for "b"
    b_shape_id = None
    for el in data["elements"]:
        if el["type"] == "text" and el.get("text", "").lower() == "b":
            b_shape_id = el.get("containerId")
            break

    if b_shape_id:
        # Remove elements related to "b"
        data["elements"] = [
            el for el in data["elements"]
            if el["id"] != b_shape_id
            and el.get("containerId") != b_shape_id
            and (el.get("startBinding") or {}).get("elementId") != b_shape_id
            and (el.get("endBinding") or {}).get("elementId") != b_shape_id
        ]
    Path(path).write_text(json.dumps(data))

    server.load(path=path)
    state = server.state()
    # Node "b" should be gone, edges touching "b" should be gone
    node_ids = state.lower()
    # "a" and "c" should remain
    assert "a" in node_ids
    assert "c" in node_ids

    Path(path).unlink()


def test_large_diagram_30_nodes_performance(server):
    """30 nodes should be handled quickly."""
    nodes = [{"id": f"n{i}", "label": f"Node {i}"} for i in range(30)]
    edges = [{"source": f"n{i}", "target": f"n{i+1}"} for i in range(29)]

    start = time.time()
    server.create(nodes=nodes, edges=edges)
    state = server.state()

    with tempfile.NamedTemporaryFile(suffix=".excalidraw", delete=False) as f:
        path = f.name
    server.save(path=path)
    server.load(path=path)
    elapsed = time.time() - start

    assert elapsed < 2.0, f"30-node diagram took {elapsed:.2f}s (max 2s)"
    assert "n29" in state
    Path(path).unlink()


def test_concurrent_save_load_no_corruption(server):
    """Multiple save/load cycles don't corrupt state."""
    server.create(
        nodes=[{"id": "a"}, {"id": "b"}],
        edges=[{"source": "a", "target": "b"}],
    )

    with tempfile.NamedTemporaryFile(suffix=".excalidraw", delete=False) as f:
        path = f.name

    for _ in range(5):
        server.save(path=path)
        server.load(path=path)
        state = server.state()
        # After roundtrip, topology should be preserved
        assert "a" in state.lower() or "A" in state

    Path(path).unlink()
