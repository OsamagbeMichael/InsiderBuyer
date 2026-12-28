from datetime import date

import pytest

from insider import ngx, scan

NOTICE = """Lagos, 26 June 2024
Notification of Share Dealing by Insiders
1. Details of the Director/Insider
a) Name Ada Obi
2. Reason for the notification
a) Position/status Executive Director
b) Initial notification/Amendment Initial Notification
3. Details of the issuer
a) Name Example Plc
b) Legal Entity Identifier 029200
4. Details of the transaction(s): to be repeated for (i) each type of instrument
a) Description of the financial instrument, type of instrument Ordinary Shares
Identification Code ISIN: NGEXAMPLE001
b) Nature of the transaction Purchase of shares
c) Price(s) and volume(s) 72,200 shares at N1.92 per share
d) Aggregate information
- Aggregated volume 72,200
- Price N1.92
e) Date of Transaction 25th June 2024
f) Place of Transaction Lagos"""


def read(text):
    return scan.parse(text, "NGX-1", "EXAMPLE", "Example Plc", date(2024, 6, 26))


def test_reads_a_clean_scan():
    t = read(NOTICE)
    assert (t["insider_name"], t["code"], t["shares"], t["price"]) == ("Ada Obi", "P", 72200, 1.92)
    assert str(t["trade_date"]) == "2024-06-25"


@pytest.mark.parametrize("good, misread", [
    ("- Aggregated volume 72,200", "- Aggregated volume 12,200"),   # a 7 read as a 1
    ("- Price N1.92", "- Price N7.92"),
    ("at N1.92 per share", "at N1.9% per share"),                   # close, but one price must match exactly
    ("72,200 shares at N1.92 per share", "see attached"),           # nothing to check the total against
    ("25th June 2024", "2gth June 2024"),                           # must not become 2 June
])
def test_a_number_that_is_not_proved_twice_goes_to_review(good, misread):
    assert good in NOTICE
    with pytest.raises(ngx.NeedsReview):
        read(NOTICE.replace(good, misread))


def test_repairs_the_layout_without_touching_numbers():
    assert str(read(NOTICE.replace("25th June", '25" June'))["trade_date"]) == "2024-06-25"
    moved = NOTICE.replace("c) Price(s) and volume(s) 72,200 shares at N1.92 per share",
                           "72,200 shares at\nPrice(s) and volume(s) N1.92")
    assert read(moved)["shares"] == 72200


def test_a_divestment_is_a_sale_and_a_staff_plan_is_not_a_bet():
    assert read(NOTICE.replace("Purchase of shares", "Sale of shares (Divestment)"))["code"] == "S"
    assert read(NOTICE.replace("Purchase of shares", "Purchase under employee share ownership program"))["code"] == "A"


def test_words_go_back_into_reading_order_on_a_tilted_page():
    tilt = 0.02
    found = [(t, x, y + tilt * x, 0.02, tilt) for t, x, y in
             [("Ada Obi", 0.5, 0.10), ("Name", 0.1, 0.10), ("Price", 0.1, 0.14), ("N1.92", 0.5, 0.14)]]
    assert scan.rows(found) == "Name Ada Obi\nPrice N1.92"


def test_one_misread_letter_does_not_make_a_second_person():
    assert scan.same_person("Tunde Exampie", ["Tunde Example", "Ada Obi"]) == "Tunde Example"
    assert scan.same_person("Ben Eze", ["Tunde Example", "Ada Obi"]) is None
    assert scan.same_person("Ben Eze", []) is None


def test_without_a_mac_a_scan_waits_for_review(monkeypatch, tmp_path):
    monkeypatch.setattr(scan, "available", lambda: False)
    monkeypatch.setattr(scan.config, "ROOT", tmp_path)
    with pytest.raises(ngx.NeedsReview, match="scan"):
        scan.read_text(b"", "NGX-1")
