"""MCP tools. Importing this package registers every tool on `mcp`."""

from . import bosses, catalogs, characters, roster, teams
from .app import mcp

__all__ = ["bosses", "catalogs", "characters", "mcp", "roster", "teams"]
