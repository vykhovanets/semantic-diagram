"""Entry point: python -m semantic_diagram"""

from semantic_diagram.mcp_app import mcp


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
