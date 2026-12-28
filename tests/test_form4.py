"""Checks the Form 4 parser against a real filing (a director's sale at 908 Devices)."""
from pathlib import Path

from insider.form4 import parse

FIXTURE = Path(__file__).parent / "fixtures" / "form4_sale.txt"


def test_parses_a_real_form4():
    rows = parse(FIXTURE.read_text(), "0001836988-26-000033", "2026-12-04")
    assert len(rows) >= 1
    first = rows[0]
    assert first["ticker"] == "MASS"
    assert first["issuer_cik"] == "1555279"  # leading zeros stripped
    assert first["insider_name"] == "Brown Christopher D."
    assert first["is_director"] is True
    assert first["title"] == "Director"
    assert first["code"] == "S"
    assert first["shares"] == 30000
    assert first["price"] == 10.15
    assert first["trade_date"] == "2026-12-02"


def test_text_without_xml_gives_no_rows():
    assert parse("no xml here", "x", "2026-12-04") == []


def test_date_with_timezone_is_trimmed():
    text = FIXTURE.read_text().replace("<value>2026-12-02</value>", "<value>2026-12-02-05:00</value>")
    assert parse(text, "x", "2026-12-04")[0]["trade_date"] == "2026-12-02"


def test_impossible_dates_are_dropped():
    for typo in ("0023-06-23", "2027-01-05"):
        text = FIXTURE.read_text().replace("<value>2026-12-02</value>", f"<value>{typo}</value>")
        assert all(r["trade_date"] != typo for r in parse(text, "x", "2026-12-04"))


def test_a_line_with_no_trade_code_is_dropped_and_the_rest_kept():
    text = FIXTURE.read_text()
    before = parse(text, "x", "2026-12-04")
    broken = text.replace(f"<transactionCode>{before[0]['code']}</transactionCode>", "", 1)
    assert parse(broken, "x", "2026-12-04") == before[1:]
