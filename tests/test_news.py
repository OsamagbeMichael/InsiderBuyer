from datetime import date
from unittest.mock import MagicMock

from insider import news


def about(*rows):
    names = ("form", "filingDate", "accessionNumber", "primaryDocument", "items")
    return {"cik": "0000123", "filings": {"recent": dict(zip(names, map(list, zip(*rows))))}}


def test_only_items_that_mean_something_and_only_lately():
    found = news.announcements(about(("8-K", "2026-12-01", "1-26-3", "a.htm", "2.02,9.01"), ("424B5", "2026-11-20", "1-26-2", "b.htm", ""),
                                     ("8-K", "2026-11-10", "1-26-1", "c.htm", "7.01"), ("8-K", "2026-01-01", "1-26-0", "d.htm", "1.03")), date(2026, 12, 29))
    assert found["since"] == "2026-09-30"
    assert [(i["kind"], i["date"]) for i in found["items"]] == [("results", "2026-12-01"), ("offering", "2026-11-20")]
    assert found["items"][0]["url"].endswith("/123/1263/a.htm")


def test_quiet_is_different_from_not_filing_announcements():
    assert news.announcements(about(("8-K", "2026-01-01", "1", "a.htm", "2.02")), date(2026, 12, 29))["items"] == []
    assert news.announcements(about(("6-K", "2026-12-01", "1", "a.htm", "")), date(2026, 12, 29)) is None


PERSON = "<reportingPersonInfo><reportingPersonName>{}</reportingPersonName><percentOfClass>{}</percentOfClass></reportingPersonInfo>"


def filing(cik, *people, target=123, title="Common Stock"):
    about = f"<issuerCIK>{target:010}</issuerCIK><securitiesClassTitle>{title}</securitiesClassTitle>"
    return f'<?xml version="1.0" encoding="UTF-8"?><e xmlns="x"><cik>{cik}</cik>{about}{"".join(PERSON.format(*p) for p in people)}</e>'


def test_one_filing_is_one_stake_however_many_names_it_lists():
    assert news.stake(filing(7, ("Fund LP", "9.9"), ("Its Manager LLC", "9.9"), ("Its Boss", "2")), "0000123") == {"filer": "7", "name": "Fund LP", "percent": 9.9}


def test_an_impossible_or_missing_stake_is_left_out():
    assert news.stake(filing(7, ("Fund LP", "990")), "123") is None
    assert news.stake("<e/>", "123") is None


def test_the_newest_filing_wins_and_known_ones_are_not_downloaded_again(monkeypatch):
    company = about(("SCHEDULE 13G/A", "2026-11-01", "2", "p.xml", ""), ("SCHEDULE 13G", "2026-01-01", "1", "p.xml", ""), ("4", "2026-01-01", "0", "x", ""))
    get = MagicMock(side_effect=[MagicMock(text=filing(7, ("Fund LP", "3.1"))), MagicMock(text=filing(7, ("Fund LP", "9.9")))])
    monkeypatch.setattr(news.edgar, "_get", get)
    found = news.owners(company, None)
    assert [(o["percent"], o["filed"]) for o in found] == [(3.1, "2026-11-01")]   # it sold down, so the 9.9% must not come back
    get.side_effect = [None]
    assert news.owners(company, found) == found and get.call_count == 3


def test_a_filing_about_another_company_or_a_side_class_is_not_a_stake_in_this_one():
    assert news.stake(filing(123, ("Emerson", "100"), target=456), "123") is None
    assert news.stake(filing(7, ("Family LP", "99.9"), title="Class B Common Stock"), "123") is None
    assert news.stake(filing(7, ("Fund LP", "6"), title="Class A Common Stock"), "123")["percent"] == 6
