"""Splitting long texts into pieces for the search index."""

import re


def split_text(text: str, max_chars: int = 800) -> list[str]:
    """Split at line or sentence ends so each part fits what the embedding model reads."""
    parts: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        sentence = " ".join(sentence.split())
        if not sentence:
            continue
        if parts and len(parts[-1]) + len(sentence) < max_chars:
            parts[-1] += f" {sentence}"
        else:
            parts.append(sentence)
    return parts
