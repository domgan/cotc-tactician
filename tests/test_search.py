"""Tests for the search index: pieces, keyword ranking and merging."""

from pathlib import Path

import pytest

from src.models import (
    Boss,
    Character,
    ContentType,
    Difficulty,
    Enemy,
    Job,
    Mechanic,
    Skill,
)
from src.text_pieces import split_text
from src.text_search import KeywordIndex
from src.vector_store import VectorStore


class _CountingEmbedding:
    """Every text gets the same vector, so only keywords decide the order."""

    def __init__(self):
        self.embedded: list[str] = []

    def __call__(self, texts: list[str]) -> list[list[float]]:
        self.embedded.extend(texts)
        return [[1.0, 0.0] for _ in texts]


def _skill(effect: str) -> Skill:
    return Skill(
        skill_category="ex", skill_type="buff", target="all_allies", effects=[effect], name="Gift"
    )


def _char(char_id: str, *effects: str) -> Character:
    return Character(
        id=char_id,
        display_name=char_id.title(),
        rarity=5,
        job=Job.CLERIC,
        skills=[_skill(e) for e in effects],
    )


@pytest.fixture
def store(tmp_path: Path) -> VectorStore:
    return VectorStore(persist_directory=tmp_path, embedding_function=_CountingEmbedding())


def test_split_text_keeps_every_word_and_the_limit():
    text = "First sentence. Second one!\n- a list item\n" + "word " * 30
    parts = split_text(text, max_chars=40)
    assert " ".join(parts).split() == text.split()
    assert parts[0] == "First sentence. Second one!"


def test_rare_words_outrank_common_ones():
    index = KeywordIndex(["raise attack", "raise attack", "grants undying"])
    scores = index.scores("raise undying")
    assert scores[2] > scores[0] == scores[1] > 0
    assert index.scores("nothing shared") == [0, 0, 0]
    assert KeywordIndex([]).scores("anything") == []


def test_synonyms_and_endings_count_as_the_same_word():
    index = KeywordIndex(["Lower Shield Points of All Foes", "Heal"], [["enemy", "foe"]])
    assert index.scores("enemies")[0] > 0
    assert index.scores("shields")[0] > 0


def test_boss_pieces_cover_mechanics_and_enemies():
    boss = Boss(
        id="duo",
        display_name="Duo",
        content_type=ContentType.NPC_BATTLE,
        difficulty=Difficulty.HARD,
        enemies=[Enemy(name="Guard", notes="Covers the mage")],
        mechanics=[
            Mechanic(
                name="Barrier",
                mechanic_type="passive",
                trigger="Until the mage dies",
                target="self",
                effects=["Most hits do 1 damage"],
                threat_level="critical",
                counter_strategy="Kill the mage first",
            )
        ],
    )
    pieces = boss.get_search_pieces()
    assert any("Most hits do 1 damage" in p and "Until the mage dies" in p for p in pieces)
    assert any("Covers the mage" in p for p in pieces)
    assert all(p.startswith("Duo") for p in pieces)


def test_search_finds_a_skill_and_returns_the_piece(store):
    store.index_all([_char("ada", "Heal", "Grant Undying"), _char("bob", "Heal")], [], [])
    (first, *_) = store.search_characters("undying")
    assert first["id"] == "ada"
    assert "Grant Undying" in first["document"]
    assert [r["id"] for r in store.search_characters("undying", ids=["bob"])] == ["bob"]
    assert store.get_collection_stats() == {"characters": 2, "bosses": 0, "teams": 0}


def test_only_changed_pieces_are_embedded_again(store):
    store.index_all([_char("ada", "Heal"), _char("bob", "Heal")], [], [])
    store._embedding_fn.embedded.clear()

    store.index_all([_char("ada", "Revive")], [], [])
    assert len(store._embedding_fn.embedded) == 1
    assert "Revive" in store._embedding_fn.embedded[0]
    assert store.get_collection_stats()["characters"] == 1
    assert [r["id"] for r in store.search_characters("heal")] == ["ada"]


def test_interrupted_indexing_is_not_taken_as_complete(store):
    store.index_all([_char("ada", "Heal")], [], [])
    store.set_data_fingerprint("abc")

    store._embedding_fn = None  # Embedding fails halfway
    with pytest.raises(TypeError):
        store.index_all([_char("ada", "Revive")], [], [])
    assert store.get_data_fingerprint() is None


def test_an_empty_filter_finds_nobody(store):
    store.index_all([_char("ada", "Heal")], [], [])
    assert store.search_characters("heal", ids=[]) == []


def test_an_index_from_an_older_version_is_outdated(store, tmp_path):
    store.set_data_fingerprint("abc")
    assert store.get_data_fingerprint() == "abc"
    (tmp_path / VectorStore.FINGERPRINT_FILE).write_text("abc")
    assert store.get_data_fingerprint() is None
