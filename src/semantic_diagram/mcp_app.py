"""MCP stdio transport for the semantic diagram server."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from semantic_diagram.server import DiagramServer

# =============================================================================
# MCP App
# =============================================================================

mcp = FastMCP(
    name="semantic-diagram",
    instructions=(
        "Semantic diagramming server. Create and edit diagrams using "
        "topology (nodes, edges, groups) — layout and rendering are automatic. "
        "Use `state` to see the current diagram. Use `save` to write .excalidraw files."
    ),
)

_server = DiagramServer()


@mcp.tool(description="Create a new diagram (replaces current). Returns compact topology.")
def create(
    nodes: list[dict] | None = None,
    edges: list[dict] | None = None,
    groups: list[dict] | None = None,
) -> str:
    """Create diagram. nodes: [{id, label?, type?, style?}], edges: [{source, target, label?}], groups: [{id, label?, children}]."""
    return _server.create(nodes=nodes, edges=edges, groups=groups)


@mcp.tool(description="Add elements to current diagram. Returns updated topology.")
def add(
    nodes: list[dict] | None = None,
    edges: list[dict] | None = None,
    groups: list[dict] | None = None,
) -> str:
    """Add to existing diagram. Same format as create."""
    return _server.add(nodes=nodes, edges=edges, groups=groups)


@mcp.tool(description="Update a single element by ID. Returns updated topology.")
def update(id: str, label: str | None = None, type: str | None = None, style: str | None = None) -> str:
    """Update node/edge/group properties."""
    changes = {k: v for k, v in {"label": label, "type": type, "style": style}.items() if v is not None}
    return _server.update(id=id, **changes)


@mcp.tool(description="Remove elements by ID. Removing a node cascades to its edges.")
def remove(ids: list[str]) -> str:
    """Remove nodes, edges, or groups."""
    return _server.remove(ids=ids)


@mcp.tool(description="Get current diagram topology (nodes, edges, groups).")
def state() -> str:
    """Compact topology representation."""
    return _server.state()


@mcp.tool(description="Render and save diagram to .excalidraw file.")
def save(path: str) -> str:
    """Save diagram to path. Creates valid .excalidraw JSON."""
    return _server.save(path=path)


@mcp.tool(description="Load diagram from .excalidraw file (replaces current graph).")
def load(path: str) -> str:
    """Parse .excalidraw file and restore topology."""
    return _server.load(path=path)


@mcp.tool(description="Semantic diff. Pass path to detect external edits (VS Code). Without path, diffs in-memory changes since last save/load.")
def diff(path: str | None = None) -> str:
    """What changed. Use path to reload file and compare against current state."""
    return _server.diff(path=path)
