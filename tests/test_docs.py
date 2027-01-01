"""The README describes the MCP tools that really exist."""

import re
from pathlib import Path

from src.mcp_tools import mcp

README = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")


async def test_readme_lists_every_mcp_tool():
    registered = {tool.name for tool in await mcp.list_tools()}
    section = README.split("### MCP Tools", 1)[1].split("\n## ", 1)[0]
    listed = re.findall(r"^\| `(\w+)`", section, re.MULTILINE)

    assert sorted(listed) == sorted(registered)
    assert f"**MCP Server**: {len(registered)} tools" in README
