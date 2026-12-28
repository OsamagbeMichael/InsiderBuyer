"""Checks for the Nigerian form reader. The layouts copy real NGX notices; the people are made up."""
from datetime import date

import pytest

from insider.ngx import NeedsReview, parse, parse_date, person_key

FORM = """Lagos, 27th November 2026 Notification of Share Dealing by Insiders
1. Details of the Director/Insider a) Name {name} 2. Reason for the notification
a) Position/status {position} b) Initial notification/Amendment {kind}
3. Details of the issuer a) Name Example Plc b) Legal Entity Identifier 029200000000000000
4. Details of the transaction(s): to be repeated for (i) each type of instrument
a) Description of the financial instrument Ordinary Shares ISIN: NGEXAMPLE001
b) Nature of the transaction {nature} c) Price(s) and volume(s) {lines}
d) Aggregate information - Aggregated volume - Price {total}
e) Date of Transaction {when} f) Place of Transaction Lagos"""


def read(**changes):
    fields = dict(name="Mrs. Ada Example", position="Executive Director", kind="Initial Notification",
                  nature="Purchase of Shares", lines="1,000 units at N10.00 per share",
                  total="1,000 units N10.00", when="26th November 2026") | changes
    return parse(FORM.format(**fields), "NGX-1", "EXAMPLE", "EXAMPLE PLC", date(2026, 11, 27))


def test_reads_a_simple_purchase():
    t = read()
    assert (t["code"], t["shares"], t["price"], t["trade_date"]) == ("P", 1000, 10.0, "2026-11-26")
    assert t["is_director"] and t["currency"] == "NGN" and t["issuer_cik"] == "NG:EXAMPLE"


def test_lines_must_add_up_to_the_total():
    assert read(lines="600 units at N10.00 400 units at N10.10")["shares"] == 1000
    with pytest.raises(NeedsReview, match="add up"):
        read(lines="600 units at N10.00 900 units at N10.10")


def test_page_footer_is_not_counted_as_shares():
    assert read(lines="1,000 units at N10.00 per share RC 829196 T: 0916 983 0370")["shares"] == 1000


def test_stray_space_inside_a_number():
    assert read(lines="1,500,000 units at N3.40 2, 800,000 units at N3.45", total="4,300,000 units N3.43")["shares"] == 4_300_000


def test_split_digits_are_never_guessed():
    # "N81 1 . 20" is really 811.20. Reading 81 would be silently wrong.
    with pytest.raises(NeedsReview, match="split"):
        read(lines="22 shares @ N81 1 . 20 per share", total="22 shares N81 1 . 20")


@pytest.mark.parametrize("nature, code", [
    ("Sales", "S"), ("S ale of shares", "S"), ("BUY", "P"),
    ("Transfer of Shares from Share Acquisition Scheme", "A"),   # a gift from the company, not a bet
])
def test_nature_of_transaction(nature, code):
    assert read(nature=nature)["code"] == code


def test_trade_dated_after_the_notice_goes_to_review():
    with pytest.raises(NeedsReview, match="does not fit"):
        read(when="28 November 2026")


def test_amendments_and_scans_go_to_review():
    with pytest.raises(NeedsReview, match="amendment"):
        read(kind="Amendment")
    with pytest.raises(NeedsReview, match="scanned"):
        parse("", "NGX-1", "X", "X", date(2026, 1, 1))


@pytest.mark.parametrize("raw, expected", [
    ("1/12/2026", date(2026, 12, 1)),               # day first, not January
    ("November 20, 2026.", date(2026, 11, 20)),
    ("June 27th, 2025", date(2025, 6, 27)),
    ("17th September 2026", date(2026, 9, 17)),
    ("September 22 – 23, 2026", date(2026, 9, 22)),  # a range: use the first day
    ("soon", None),
])
def test_dates(raw, expected):
    assert parse_date(raw) == expected


def test_same_person_written_two_ways():
    assert person_key("OKPALA CHIBUZOR") == person_key("Mr. Chibuzor Okpala")


@pytest.mark.parametrize("position, insider", [
    ("Shareholder", False),
    ("Significant Shareholder", False),
    ("Director and Substantial Shareholder", True),
    ("Chief Financial Officer", True),
    ("Employee of Example Plc (GM, Nile Delta)", True),
    ("Employee of Example Plc (Graduate Trainee)", False),
    ("Connected person to an employee of Example Plc", False),
    ("Relative of the Managing Director", False),
    ("PA to Chairman", False),
    ("Personal Assistant to Group CEO", False),
    ("Company founded by the Board Chairman", False),
    ("Site Manager", False),
    ("Finance Officer", False),
    ("Head Trader", False),
    ("Head, Head Office and International Operations", True),
    ("Assistant General Manager", True),
    ("Group Company Secretary", True),
])
def test_only_people_who_run_the_company_count(position, insider):
    trade = read(position=position)
    assert (trade["is_officer"] or trade["is_director"]) == insider


def test_average_price_is_weighted_by_shares():
    trade = read(lines="900 units at N10.00 per share 100 units at N20.00 per share", total="1,000 units N15.00")
    assert trade["price"] == 11.0


def test_stated_price_outside_the_listed_prices_goes_to_review():
    with pytest.raises(NeedsReview, match="outside"):
        read(lines="PRICE N18.15 N18.80 VOLUME 600 400", total="1,000 units N24.65")


def test_joined_letters_in_a_pdf():
    text = FORM.format(name="Ada", position="Chief Risk Officer", kind="Initial", nature="Purchase", lines="1,000 units at N10",
                       total="1,000 units N10", when="26th November 2026").replace("fi", "ﬁ")
    assert parse(text, "NGX-1", "X", "X", date(2026, 11, 27))["title"] == "Chief Risk Officer"


def test_price_typo_in_a_line_goes_to_review():
    with pytest.raises(NeedsReview, match="does not match"):
        read(lines="1,000 units at N35,070 per share", total="1,000 units N350.70")
