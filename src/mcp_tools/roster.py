"""Tools that read and change the player's saved roster."""

from ..models import RosterEntry
from ..roster import (
    import_roster_yaml,
    load_roster_with_meta,
    upsert_roster_characters,
)
from ..roster import (
    remove_roster_characters as remove_chars_from_roster,
)
from .app import get_retrieval, known_character_ids, mcp


@mcp.tool()
def get_my_roster() -> dict:
    """
    Get the player's saved character roster (owned units + investment).

    Call before team planning. If not configured, returns configured=false —
    proceed with the full character pool and suggest `cotc-tactician roster-ui`.

    Returns:
        path, owned_count, characters dict, skipped_invalid_ids from lenient load.
        `error` means the file is invalid: tell the user, nothing was filtered by roster.
    """
    retrieval = get_retrieval()
    known = known_character_ids(retrieval)
    return load_roster_with_meta(known_ids=known)


@mcp.tool()
def set_roster_characters(characters: dict[str, dict]) -> dict | str:
    """
    Upsert owned characters in the saved roster.

    Args:
        characters: Map of character_id → {awakening: 0-4, au: bool, ult_level: 0-20}.
                    Example: {"solon": {"awakening": 4, "au": true, "ult_level": 20}}

    Returns:
        Updated roster summary or error message.
    """
    retrieval = get_retrieval()
    known = known_character_ids(retrieval)
    try:
        updates = {cid: RosterEntry.model_validate(data) for cid, data in characters.items()}
        upsert_roster_characters(updates, known_ids=known)
    except ValueError as e:
        return str(e)
    return load_roster_with_meta(known_ids=known)


@mcp.tool()
def remove_roster_characters(character_ids: list[str]) -> dict | str:
    """
    Remove characters from the saved roster.

    Args:
        character_ids: Character IDs to remove from ownership.

    Returns:
        Updated roster summary or error message.
    """
    retrieval = get_retrieval()
    try:
        remove_chars_from_roster(character_ids)
    except ValueError as e:
        return str(e)
    return load_roster_with_meta(known_ids=known_character_ids(retrieval))


@mcp.tool()
def import_roster_yaml_content(yaml_content: str, merge: bool = False) -> dict | str:
    """
    Import roster from YAML text (replace or merge into saved roster).

    Args:
        yaml_content: Full or partial roster YAML (schema_version + characters map).
        merge: If true, merge into existing roster; if false, replace entirely.

    Returns:
        Updated roster summary or error message.
    """
    retrieval = get_retrieval()
    known = known_character_ids(retrieval)
    try:
        import_roster_yaml(yaml_content, merge=merge, known_ids=known)
    except ValueError as e:
        return str(e)
    return load_roster_with_meta(known_ids=known)
