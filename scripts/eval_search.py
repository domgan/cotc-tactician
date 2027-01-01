"""
Score boss and character search against tests/search_eval.yaml.

A question is worth 1 point when enough correct answers are in the top 10. Run it before
and after changing what is indexed or how results are ranked:

    uv run python scripts/eval_search.py
"""

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.paths import get_data_dir  # noqa: E402
from src.retrieval import RetrievalService  # noqa: E402
from src.vector_store import VectorStore  # noqa: E402

QUESTIONS = ROOT / "tests" / "search_eval.yaml"
TOP = 10


def correct_ranks(found: list[str], expected: list[str]) -> list[int]:
    """1-based positions of correct answers; an EX version of an expected boss is correct."""
    return [
        rank
        for rank, found_id in enumerate(found, 1)
        if found_id in expected or re.sub(r"-ex\d$", "", found_id) in expected
    ]


def score(ranks: list[int], need: int) -> float:
    return min(len(ranks), need) / need


def main() -> None:
    store = VectorStore()
    RetrievalService(get_data_dir(), store).initialize()
    searches = {"bosses": store.search_bosses, "characters": store.search_characters}

    total, count = 0.0, 0
    for kind, questions in yaml.safe_load(QUESTIONS.read_text(encoding="utf-8")).items():
        points = 0.0
        print(f"\n{kind}")
        for item in questions:
            found = [r["id"] for r in searches[kind](item["q"], n_results=TOP)]
            ranks = correct_ranks(found, item["expect"])
            points += (earned := score(ranks, item.get("need", 1)))
            print(f"  {earned:.2f}  first {ranks[0] if ranks else '-':>2}  {item['q']}")
        print(f"  = {points:.1f} of {len(questions)}")
        total, count = total + points, count + len(questions)
    print(f"\nTotal: {total:.1f} of {count}")


if __name__ == "__main__":
    main()
