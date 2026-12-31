"""Data locations shared by the CLI, the MCP server and the roster UI."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent


def get_data_dir() -> Path:
    """Game data directory (override with COTC_DATA_DIR)."""
    return Path(os.environ.get("COTC_DATA_DIR") or PROJECT_ROOT / "data")


def get_vector_store_dir() -> Path:
    """Vector index directory (override with COTC_VECTOR_DIR)."""
    return Path(os.environ.get("COTC_VECTOR_DIR") or PROJECT_ROOT / ".vectordb")
