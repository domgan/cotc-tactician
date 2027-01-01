"""Regex, name and keyword matching shared by kit, catalogue, note and boss search."""

import math
import re
import unicodedata
from collections import Counter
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


_STOP_WORDS = frozenset(
    "a an and are as at be by can for from has he her his i if in is it its me my of on or "
    "she that the their them they this to until was when which who whole will with you your".split()
)


def _stem(word: str) -> str:
    """Drop common endings, so "grants", "granted" and "grant" match."""
    return re.sub(r"(?<=\w{3})(ies|ing|ed|es|s|e|y)$", "", word)


def _keywords(text: str) -> list[str]:
    """Lowercase stems without stop words."""
    return [_stem(w) for w in re.findall(r"\w+", text.lower()) if w not in _STOP_WORDS]


class KeywordIndex:
    """
    BM25 ranking: rare words count more, and long texts don't win by length.

    Words in the same synonym group count as one word.
    """

    SATURATION = 1.5
    LENGTH_WEIGHT = 0.75

    def __init__(self, texts: list[str], synonym_groups: Iterable[Iterable[str]] = ()):
        self._same_as = {
            _stem(word): _stem(group[0]) for group in map(list, synonym_groups) for word in group
        }
        self._counts = [Counter(self._words(text)) for text in texts]
        self._lengths = [counts.total() for counts in self._counts]
        self._average_length = sum(self._lengths) / len(texts) if texts else 0
        self._texts_with = Counter(word for counts in self._counts for word in counts)

    def _words(self, text: str) -> list[str]:
        return [self._same_as.get(word, word) for word in _keywords(text)]

    def scores(self, query: str) -> list[float]:
        """One score per text, in the order they were given; 0 means no shared word."""
        total = len(self._counts)
        weights = {
            word: math.log(1 + (total - n + 0.5) / (n + 0.5))
            for word in set(self._words(query))
            if (n := self._texts_with[word])
        }
        return [
            sum(
                weight * self._term_score(counts[word], length)
                for word, weight in weights.items()
                if word in counts
            )
            for counts, length in zip(self._counts, self._lengths, strict=True)
        ]

    def _term_score(self, count: int, length: int) -> float:
        relative_length = length / self._average_length
        penalty = 1 - self.LENGTH_WEIGHT + self.LENGTH_WEIGHT * relative_length
        return count * (self.SATURATION + 1) / (count + self.SATURATION * penalty)
