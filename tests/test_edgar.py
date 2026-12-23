from datetime import date
from types import SimpleNamespace

from insider import edgar


def test_a_filing_listed_twice_is_downloaded_once(monkeypatch):
    index = ("4    ACME INC      123  20261204  edgar/data/123/0001-26-000001.txt\n"
             "4    DOE JANE      456  20261204  edgar/data/456/0001-26-000001.txt\n"
             "4/A  ACME INC      123  20261204  edgar/data/123/0001-26-000002.txt\n")
    monkeypatch.setattr(edgar, "_get", lambda url: SimpleNamespace(text=index))
    assert len(edgar.daily_form4_paths(date(2026, 12, 4))) == 1
