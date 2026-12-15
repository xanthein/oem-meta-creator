import subprocess

import pytest

from oem_meta_creator.book import fetch_book, select_rows, split_ids, strip_prefix
from oem_meta_creator.config import DEFAULT_PROJECTS
from oem_meta_creator.tables import SkipError


def test_select_rows_exact_status():
    rows = [{"Status": s} for s in ("In-Flight", "Planning", "Rejected. Planning", "Reviewing")]
    assert select_rows(rows, DEFAULT_PROJECTS["stella"]) == rows[:2]


def test_select_rows_somerville_uses_stage():
    rows = [{"Status": "G", "Stage": "In-Flight"}, {"Status": "D", "Stage": "Delivered"}]
    assert select_rows(rows, DEFAULT_PROJECTS["somerville"]) == rows[:1]


def test_split_ids():
    assert split_ids("8F0C, 8F0D", True) == ["8f0c", "8f0d"]
    assert split_ids("0x0EE7\n0x0EE8", True) == ["0ee7", "0ee8"]
    assert split_ids("0X0E06", True) == ["0e06"]
    assert split_ids("R3Q", False) == ["R3Q"]
    with pytest.raises(SkipError):
        split_ids("  ", True)


def test_strip_prefix():
    assert strip_prefix("raccoon-sharmee", ["raccoon"]) == "sharmee"
    assert strip_prefix("raccoon-temujin-refresh", ["raccoon"]) == "temujin-refresh"
    assert strip_prefix("sharmee", ["raccoon"]) == "sharmee"


def test_fetch_book_uses_gh():
    calls = []

    def runner(argv, **kw):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout='[{"a": 1}]', stderr="")

    assert fetch_book("stella", runner=runner) == [{"a": 1}]
    assert calls[0][:2] == ["gh", "api"]
    assert "ref=stella" in calls[0][2]
