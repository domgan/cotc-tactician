"""Regex and name matching shared by kit, catalogue and community-note search."""

import re
import unicodedata
from collections.abc import Iterable

from .data_loader import CatalogT


def compile_terms(terms: Iterable[str]) -> list[re.Pattern[str]]:
    """Case-insensitive patterns for non-blank terms; an invalid regex matches literally."""
    patterns = []
    for term in terms:
        if not term.strip():
            continue
        try:
            patterns.append(re.compile(term, re.IGNORECASE))
        except re.error:
            patterns.append(re.compile(re.escape(term), re.IGNORECASE))
    return patterns


def normalize_name(value: str) -> str:
    """Letters and digits only, lowercase, accents dropped ("Hägen" -> "hagen")."""
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", value).lower())


def match_by_name(items: dict[str, CatalogT], query: str) -> list[CatalogT]:
    """
    Items matching a query by ID, else by exact name/alias, else by partial name/alias.

    A name typed exactly wins over one that only matches without punctuation, so
    "Stamp Sword+" doesn't also find "Stamp Sword".
    """
    if item := items.get(query.lower()):
        return [item]
    if literal := [
        i for i in items.values() if query.lower() in (n.lower() for n in (i.name, *i.aliases))
    ]:
        return literal

    key = normalize_name(query)
    if not key:
        return []
    names = {i.id: [normalize_name(n) for n in (i.name, *i.aliases)] for i in items.values()}
    exact = [i for i in items.values() if key in names[i.id]]
    return exact or [i for i in items.values() if any(key in n for n in names[i.id])]


def search_catalog(
    items: Iterable[CatalogT], terms: list[str], match_all: bool = False
) -> list[CatalogT]:
    """Items whose name, aliases or effect match any (or all) of the regex terms."""
    patterns = compile_terms(terms)
    if not patterns:
        return []
    combine = all if match_all else any
    return [
        item
        for item in items
        if combine(
            p.search(" ".join([item.name, *item.aliases, item.effect or ""])) for p in patterns
        )
    ]
