"""
MCP Server for COTC Tactician.

Exposes the retrieval system as MCP tools that can be called by
Claude in Cursor or other MCP-compatible clients.

Usage:
    cotc-tactician mcp-serve

IMPORTANT: MCP uses stdio for JSON-RPC communication.
- NEVER print() or write to stdout - it corrupts the protocol
- All logging must go to stderr
- Library output (progress bars, etc.) must be suppressed
"""

import logging
import os
import sys

# Suppress stdout from libraries BEFORE importing them
# This prevents progress bars and other output from corrupting MCP protocol
os.environ["TQDM_DISABLE"] = "1"  # Disable tqdm progress bars
os.environ["TRANSFORMERS_VERBOSITY"] = "error"  # Suppress transformers logging

from .mcp_tools import mcp

# Configure logging to stderr only (stdout is reserved for MCP protocol)
# Use WARNING level to minimize noise during MCP operation
logging.basicConfig(
    level=logging.WARNING,
    format="%(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)],
    force=True,  # Override any existing config
)

# Suppress noisy loggers from dependencies
logging.getLogger("sentence_transformers").setLevel(logging.ERROR)
logging.getLogger("chromadb").setLevel(logging.ERROR)
logging.getLogger("httpx").setLevel(logging.ERROR)


def run_mcp_server():
    """Run the MCP server with stdio transport."""
    # Note: No logging here - stdout is reserved for MCP protocol
    mcp.run(transport="stdio")


if __name__ == "__main__":
    run_mcp_server()
