from insider.companies import annual_report, figures, risk_section


def flow(start, end, val, filed="2026-11-01", form="10-K"):
    return {"form": form, "start": start, "end": end, "val": val, "filed": filed}


def on(end, val, filed="2026-11-01"):
    return {"form": "10-K", "end": end, "val": val, "filed": filed}


def books(unit="USD", **labels):
    return {"facts": {"us-gaap": {name: {"units": {unit: rows}} for name, rows in labels.items()}}}


COMPANY = books(
    Assets=[on("2025-12-31", 900), on("2026-09-30", 800)],
    Liabilities=[on("2026-09-30", 300)],
    CashAndCashEquivalentsAtCarryingValue=[on("2025-12-31", 99), on("2026-09-30", 60)],
    ShortTermInvestments=[on("2026-09-30", 40)],
    NetIncomeLoss=[flow("2024-01-01", "2024-12-31", -50), flow("2025-01-01", "2025-12-31", -80), flow("2026-01-01", "2026-09-30", -70)],
    Revenues=[flow("2025-01-01", "2025-12-31", 200), flow("2024-01-01", "2024-12-31", 100)],
    NetCashProvidedByUsedInOperatingActivities=[
        flow("2025-01-01", "2025-12-31", -120), flow("2025-01-01", "2025-09-30", -80), flow("2026-01-01", "2026-09-30", -60)],
)


def test_reads_the_newest_balance_sheet_and_the_last_full_year():
    f = figures(COMPANY, "2834")
    assert (f["day"], f["cash"], f["owes"]) == ("2026-09-30", 100, 300)   # cash includes short-term investments
    assert (f["year"], f["sales"], f["sales_before"], f["profit"], f["profit_before"]) == ("2025-12-31", 200, 100, -80, -50)


def test_last_12_months_of_cash():
    assert figures(COMPANY, "2834")["cash_flow"] == -120 + -60 - -80


def test_a_corrected_number_replaces_the_first_one():
    fixed = books(Assets=[on("2025-12-31", 1)], Liabilities=[on("2025-12-31", 30, "2026-05-01"), on("2025-12-31", 20, "2026-02-01")])
    assert figures(fixed, None)["owes"] == 30


def test_a_pay_report_never_replaces_the_real_profit():
    f = figures(books(Assets=[on("2025-12-31", 1)], NetIncomeLoss=[
        flow("2025-01-01", "2025-12-31", -497_889_000, "2026-02-12"), flow("2025-01-01", "2025-12-31", -497_889, "2026-04-21", "DEF 14A")]), None)
    assert f["profit"] == -497_889_000


def test_old_sales_are_never_shown_beside_a_new_profit():
    f = figures(books(Assets=[on("2025-12-31", 1)], NetIncomeLoss=[flow("2025-01-01", "2025-12-31", 5)],
                      Revenues=[flow("2018-01-01", "2018-12-31", 900)]), "2834")
    assert "sales" not in f


def test_growth_never_mixes_two_labels():
    """Talkspace: "Revenues" held one part of the business in 2024, and nothing in 2025."""
    f = figures(books(Assets=[on("2025-12-31", 1)], NetIncomeLoss=[flow("2025-01-01", "2025-12-31", 8)],
                      Revenues=[flow("2024-01-01", "2024-12-31", 28)], RevenueFromContractWithCustomerExcludingAssessedTax=[
                          flow("2024-01-01", "2024-12-31", 188), flow("2025-01-01", "2025-12-31", 229)]), "8000")
    assert (f["sales"], f["sales_before"]) == (229, 188)


def test_the_total_beats_a_part_in_the_same_year():
    f = figures(books(Assets=[on("2025-12-31", 1)], NetIncomeLoss=[flow("2025-01-01", "2025-12-31", 8)],
                      Revenues=[flow("2025-01-01", "2025-12-31", 28)],
                      RevenueFromContractWithCustomerExcludingAssessedTax=[flow("2025-01-01", "2025-12-31", 229)]), "8000")
    assert f["sales"] == 229 and "sales_before" not in f


def test_a_banks_fees_are_not_its_sales_and_deposits_are_not_debts():
    bank = books(Assets=[on("2025-12-31", 900)], Liabilities=[on("2025-12-31", 800)], NetIncomeLoss=[flow("2025-01-01", "2025-12-31", 12)],
                 RevenueFromContractWithCustomerIncludingAssessedTax=[flow("2025-01-01", "2025-12-31", 3)])
    assert figures(bank, "6022") == {
        "currency": "USD", "day": "2025-12-31", "year": "2025-12-31", "profit": 12, "profit_12m": 12, "assets": 900, "lender": True}


def test_a_missing_number_is_left_out_not_shown_as_zero():
    assert figures(books(Assets=[on("2025-12-31", 900)]), "2834") == {"currency": "USD", "day": "2025-12-31", "assets": 900}
    assert figures({"facts": {}}, None) is None


PAGE = """<a href="#toc">Table of Contents</a> <a href="#s1a"><span>Risk&#160;Factors</span></a>
<div id="s1a"></div><p>Item 1A. Risk Factors</p><p>{}</p><p>Item 1B. Unresolved Staff Comments</p>"""


def test_finds_the_risk_section():
    assert risk_section(PAGE.format("We may run out of money. " * 60)) == ("s1a", True)


def test_knows_when_a_small_company_skipped_the_list():
    assert risk_section(PAGE.format("Not required for smaller reporting companies.")) == ("s1a", False)


def test_no_section_means_no_claim():
    assert risk_section("<p>Annual report</p>") == (None, None)


def test_newest_annual_report_skips_corrections_and_quarters():
    about = {"cik": "0000123", "filings": {"recent": {
        "form": ["10-Q", "10-K/A", "10-K", "10-K"], "filingDate": ["2026-11-01", "2026-04-01", "2026-03-01", "2025-03-01"],
        "accessionNumber": ["1", "2", "0001-26-3", "4"], "primaryDocument": ["q.htm", "a.htm", "k.htm", "old.htm"]}}}
    assert annual_report(about)["url"].endswith("/123/0001263/k.htm")


def test_profit_and_sales_of_the_last_12_months():
    f = figures(COMPANY, "2834")
    assert "profit_12m" not in f   # the same nine months of last year are missing, so there is nothing to subtract
    whole = books(Assets=[on("2025-12-31", 900)], StockholdersEquity=[on("2025-12-31", 500)],
                  NetIncomeLoss=[flow("2025-01-01", "2025-12-31", 40)], Revenues=[flow("2025-01-01", "2025-12-31", 30)],
                  RevenueFromContractWithCustomerExcludingAssessedTax=[flow("2025-01-01", "2025-12-31", 400)])
    f = figures(whole, "2834")
    assert (f["profit_12m"], f["sales_12m"], f["equity"]) == (40, 400, 500)


def test_counts_profitable_years_without_a_gap():
    years = [flow(f"{y}-01-01", f"{y}-12-31", v) for y, v in ((2025, 5), (2024, -1), (2023, 3), (2021, 9), (2020, 9))]
    assert figures(books(Assets=[on("2025-12-31", 1)], NetIncomeLoss=years), None)["good_years"] == [2, 3]   # 2022 is missing
    assert "good_years" not in figures(books(Assets=[on("2025-12-31", 1)], NetIncomeLoss=years[:2]), None)


def test_reads_the_newest_share_count():
    company = books(Assets=[on("2025-12-31", 1)])
    company["facts"]["us-gaap"]["WeightedAverageNumberOfSharesOutstandingBasic"] = {"units": {"shares": [
        flow("2025-01-01", "2025-12-31", 90), flow("2025-10-01", "2025-12-31", 98)]}}
    assert "shares" not in figures(company, None)
    company["facts"]["dei"] = {"EntityCommonStockSharesOutstanding": {"units": {"shares": [on("2025-02-01", 80), on("2026-02-01", 100)]}}}
    f = figures(company, None)
    assert (f["shares"], f["shares_day"], f["shares_average"]) == (100, "2026-02-01", 98)


def test_a_business_mostly_owned_by_others_is_marked():
    def owned(ours, theirs):
        return figures(books(Assets=[on("2025-12-31", 900)], StockholdersEquity=[on("2025-12-31", ours)], MinorityInterest=[on("2025-12-31", theirs)]), None)
    assert owned(100, 40)["outsiders"] is True and "outsiders" not in owned(100, 5)
