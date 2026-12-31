"""Tests for scripts/merge_character_stats_from_csv.py."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from merge_character_stats_from_csv import merge_stats  # noqa: E402

CHARACTER = """\
# Character: Test
id: test
display_name: "Test"
hp: 100  # base
weakness_coverage:
- bow
- ice

skills:
- skill_category: active
  hp: 7
  notes: 'A long line that a YAML dumper would wrap because it is far wider than eighty characters in total.'
data_source: "https://example.com/curated"
last_updated: '2026-01-01'
"""


def test_unchanged_values_leave_the_file_untouched():
    update = {"display_name": "Test", "hp": 100, "weakness_coverage": ["bow", "ice"]}
    update["last_updated"] = "2026-12-31"
    assert merge_stats(CHARACTER, update) == CHARACTER


@pytest.mark.parametrize(
    ("update", "old", "new"),
    [
        ({"hp": 250}, "hp: 100  # base\n", "hp: 250\n"),
        ({"weakness_coverage": ["fan"]}, "- bow\n- ice\n", "- fan\n"),
    ],
)
def test_only_changed_fields_are_edited(update, old, new):
    merged = merge_stats(CHARACTER, {**update, "last_updated": "2026-12-31"})
    assert merged == CHARACTER.replace(old, new).replace("2026-01-01", "2026-12-31")


def test_missing_field_is_added_and_empty_csv_cell_is_ignored():
    merged = merge_stats(CHARACTER, {"sp": 30, "hp": None, "last_updated": "2026-12-31"})
    assert merged == CHARACTER.replace("2026-01-01", "2026-12-31") + "sp: 30\n"


def test_curated_source_is_kept():
    update = {"hp": 1, "data_source": "Community spreadsheet", "last_updated": "2026-12-31"}
    assert 'data_source: "https://example.com/curated"' in merge_stats(CHARACTER, update)
