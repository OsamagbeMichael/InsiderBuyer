"""Look up each company in the website's list: its sales, profit, cash and debts, and the risks it lists itself.

    uv run --env-file .env python -m insider.companies            companies not checked in the last week
    uv run --env-file .env python -m insider.companies --days 0   every company again

Everything comes from the company's own reports to the US SEC. If a number isn't there, it is left out, never guessed.
"""
import argparse
import html
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from insider import db, edgar, news, value

FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{}.json"
ABOUT_URL = "https://data.sec.gov/submissions/CIK{}.json"
DOC_URL = "https://www.sec.gov/Archives/edgar/data/{}/{}/{}"
ANNUAL = ("10-K", "10-KT", "20-F", "40-F")
# Only real financial reports count. Pay reports (DEF 14A) reuse the same labels, sometimes empty or in thousands,
# and being filed later they would replace the right number.
REPORTS = {f"{form}{fix}" for form in (*ANNUAL, "10-Q", "10-QT", "6-K", "8-K") for fix in ("", "/A")}
CHECK_EVERY = 7   # days

# Companies pick from a long list of official labels. Each line is one idea, best label first.
SALES = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax",
         "SalesRevenueNet", "Revenue"]
BANK_SALES = ["RevenuesNetOfInterestExpense", "Revenues"]   # a bank's "contract" revenue is only its fees
PROFIT = ["NetIncomeLoss", "ProfitLoss"]
CASH = ["CashAndCashEquivalentsAtCarryingValue", "CashAndCashEquivalents",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"]
CASH_AND_SHORT = ["CashCashEquivalentsAndShortTermInvestments"]
SHORT = ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"]
OWES = ["Liabilities"]
CASH_FLOW = ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
             "CashFlowsFromUsedInOperatingActivities"]
EQUITY = ["StockholdersEquity", "Equity"]
SHARES_AVERAGE = ["WeightedAverageNumberOfSharesOutstandingBasic", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
                  "WeightedAverageNumberOfDilutedSharesOutstanding"]


# ── Reading the numbers ───────────────────────────────────────────────────────────────────────────

class Books:
    """One company's reported numbers, looked up by label and dates."""

    def __init__(self, company_facts: dict):
        self.labels = {name: {unit: [r for r in rows if r["form"] in REPORTS] for unit, rows in label["units"].items()}
                       for group in ("us-gaap", "ifrs-full")
                       for name, label in company_facts.get("facts", {}).get(group, {}).items()}
        totals = [(row["end"], unit) for unit, rows in self.labels.get("Assets", {}).items() for row in rows]
        # The newest balance sheet decides the date and the currency. Mercer, for one, switched from euros to dollars.
        self.day, self.currency = max(totals, default=(None, None))
        self.front_page = company_facts.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])

    def rows(self, label: str) -> dict[tuple[str | None, str], float]:
        """(start, end) -> value. If a number was corrected later, the later filing wins."""
        rows = self.labels.get(label, {}).get(self.currency, [])
        return {(r.get("start"), r["end"]): r["val"] for r in sorted(rows, key=lambda r: r["filed"])}

    def on(self, labels: list[str], day: str) -> float | None:
        """A balance on one day, from the first label that has it."""
        return next((found[None, day] for found in map(self.rows, labels) if (None, day) in found), None)

    def years(self, label: str) -> dict[str, float]:
        """year end -> value for that full year."""
        return {end: value for (start, end), value in self.rows(label).items() if start and 350 <= length(start, end) <= 380}

    def year_and_before(self, labels: list[str], year: str | None = None) -> tuple[str | None, float | None, float | None]:
        """(year end, that year, the year before), both from ONE label, or growth could be a change of label.

        Some companies also use a label for one part of the business. A total can't be smaller than its part, so the
        biggest wins.
        """
        found = [years for years in map(self.years, labels) if years]
        year = year or max((max(years) for years in found), default=None)
        found = [years for years in found if year in years]
        if not found:
            return None, None, None
        best = max(found, key=lambda years: abs(years[year]))
        return year, best[year], next((best[end] for end in best if 350 <= length(end, year) <= 380), None)

    def last_12_months(self, labels: list[str]) -> float | None:
        """The 12 months up to the newest balance sheet.

        Quarterly reports only give "so far this year", so: last full year + this year so far - the same months last year.
        """
        for rows in map(self.rows, labels):
            so_far = min((start for start, end in rows if start and end == self.day), default=None)
            if not so_far:
                continue
            if 350 <= length(so_far, self.day) <= 380:
                return rows[so_far, self.day]
            full = next((r for r in rows if r[0] and 350 <= length(*r) <= 380 and abs(length(r[1], so_far)) <= 7), None)
            then = next((r for r in rows if full and r[0] and abs(length(full[0], r[0])) <= 7
                         and abs(length(*r) - length(so_far, self.day)) <= 10), None)
            if full and then:
                return rows[full] + rows[so_far, self.day] - rows[then]
        return None

    def shares(self) -> dict:
        """The share count on the front page of the newest report, and the average count used for profit per share.
        They should be close. If they aren't, insider/value.py doesn't trust the count."""
        counts = [r for r in self.front_page if r["form"] in REPORTS and r["val"] > 0]
        averages = [r for label in SHARES_AVERAGE for r in self.labels.get(label, {}).get("shares", []) if r["val"] > 0]
        if not counts or not averages:
            return {}
        newest = max(counts, key=lambda r: (r["end"], r["filed"]))
        # The newest period, and the shortest one ending then: a quarter's average is closer to today than a year's.
        average = max(averages, key=lambda r: (r["end"], r.get("start", ""), r["filed"]))
        return {"shares": newest["val"], "shares_day": newest["end"], "shares_average": average["val"]}

    def outsiders(self) -> bool:
        """True if other people own more than a tenth of the business directly, not through its shares. Its sales and
        profit then cover more than the shares do, so price x shares can't be compared with them."""
        theirs = sum(self.on([label], self.day) or 0 for label in ("MinorityInterest", "RedeemableNoncontrollingInterestEquityCarryingAmount"))
        ours = self.on(EQUITY, self.day)
        return theirs > 0 and (ours is None or theirs > 0.1 * (abs(ours) + theirs))

    def good_years(self, labels: list[str], most: int = 5) -> list[int] | None:
        """[years with a profit, years counted], going back from the newest without a gap. Needs at least three."""
        years = max(map(self.years, labels), key=lambda found: max(found, default=""))
        kept: list[str] = []
        for end in sorted(years, reverse=True):
            gap = length(end, kept[-1]) if kept else 365
            if gap < 350:
                continue   # the same year, reported with a slightly different last day
            if gap > 380 or len(kept) == most:
                break
            kept.append(end)
        return [sum(years[end] > 0 for end in kept), len(kept)] if len(kept) >= 3 else None


def length(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def is_lender(sic: str | None) -> bool:
    """Banks, brokers and insurers (industry codes 6000 to 6499) hold other people's money, so "owes" and
    "cash used" don't mean what they mean at other companies."""
    return bool(sic) and 6000 <= int(sic) < 6500


def figures(company_facts: dict, sic: str | None) -> dict | None:
    books = Books(company_facts)
    if not books.day:
        return None
    lender, out = is_lender(sic), {"currency": books.currency, "day": books.day}

    # The first profit label is the shareholders' own share. The second is used only if it is newer.
    year, profit, profit_before = max((books.year_and_before([label]) for label in PROFIT), key=lambda found: found[0] or "")
    if year:
        _, sales, sales_before = books.year_and_before(BANK_SALES if lender else SALES, year)   # the same year as the profit
        out |= {"year": year, "profit": profit, "profit_before": profit_before, "sales": sales, "sales_before": sales_before}
    if not lender:
        cash = books.on(CASH_AND_SHORT, books.day)
        if cash is None and (cash := books.on(CASH, books.day)) is not None:
            cash += books.on(SHORT, books.day) or 0
        out |= {"cash": cash, "owes": owes(books), "cash_flow": books.last_12_months(CASH_FLOW)}
        # A label can hold one part of the business, and a total can't be smaller than its part, so the biggest wins.
        out["sales_12m"] = max((s for label in SALES if (s := books.last_12_months([label])) is not None), default=None)
    out |= {"profit_12m": books.last_12_months(PROFIT), "assets": books.on(["Assets"], books.day), "equity": books.on(EQUITY, books.day),
            "good_years": books.good_years(PROFIT), "lender": lender or None, "outsiders": books.outsiders() or None, **books.shares()}
    return {k: v for k, v in out.items() if v is not None}


def owes(books: Books) -> float | None:
    """Everything the company owes: loans, unpaid bills, the lot. Companies label loans in too many ways to add up safely."""
    total = books.on(OWES, books.day)
    if total is not None:
        return total
    everything = books.on(["LiabilitiesAndStockholdersEquity", "EquityAndLiabilities"], books.day)
    owned = books.on(["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "StockholdersEquity", "Equity"], books.day)
    if everything is None or owned is None:
        return None
    return everything - owned - (books.on(["TemporaryEquityCarryingAmountAttributableToParent"], books.day) or 0)


# ── What could go wrong? ──────────────────────────────────────────────────────────────────────────

_LINK = re.compile(r"""<a\b[^>]*?href=["']#([^"']+)["'][^>]*>(.*?)</a>""", re.I | re.S)


def words(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def risk_section(page: str) -> tuple[str | None, bool | None]:
    """(where the "Risk Factors" section starts, does it list any). Small companies may legally skip the list."""
    for anchor, label in _LINK.findall(page):
        text = words(label)
        if len(text) > 60 or not re.search(r"risk\s+factors", text, re.I) or re.search(r"summary", text, re.I):
            continue
        spot = re.search(rf"""\b(?:id|name)=["']{re.escape(anchor)}["']""", page)
        if spot:
            start = words(page[spot.end():spot.end() + 40_000])[:900]
            section = re.split(r"item\s+1b|unresolved\s+staff", start, flags=re.I)[0]
            skipped = len(section) < 700 and re.search(r"not (?:required|applicable)|smaller reporting compan", section, re.I)
            return anchor, not skipped
    return None, None


def annual_report(about: dict) -> dict | None:
    """The newest annual report, without corrections (10-K/A), which often hold only a few pages."""
    recent = about["filings"]["recent"]
    for form, filed, number, doc in zip(recent["form"], recent["filingDate"], recent["accessionNumber"], recent["primaryDocument"]):
        if form in ANNUAL and doc:
            return {"form": form, "filed": filed, "url": DOC_URL.format(int(about["cik"]), number.replace("-", ""), doc)}
    return None


# ── Putting it together ───────────────────────────────────────────────────────────────────────────

def look_up(cik: str, known: dict | None, known_owners: list | None) -> tuple[str, dict | None, dict | None, dict | None, list] | None:
    """None if the SEC didn't answer, so the company is tried again next time."""
    about = edgar._get(ABOUT_URL.format(cik.zfill(10)))
    if about is None:
        return None
    about = about.json()
    found = edgar._get(FACTS_URL.format(cik.zfill(10)))   # None here is normal: funds file no such numbers
    report = annual_report(about)
    if report and known and known["url"].split("#")[0] == report["url"]:
        report = known   # same report as last time, so don't download it again
    elif report:
        page = edgar._get(report["url"])
        anchor, listed = risk_section(page.text) if page else (None, None)
        report |= {"risks": listed} | ({"url": f"{report['url']}#{anchor}"} if anchor else {})
    return (cik, figures(found.json(), about.get("sic")) if found else None, report,
            news.announcements(about, date.today()), news.owners(about, known_owners))


def try_look_up(job: tuple[str, dict | None, list | None]):
    """One company with a strange report must not stop the other 900."""
    try:
        return look_up(*job)
    except Exception as err:
        print(f"  company {job[0]} skipped: {type(err).__name__}: {err}")
        return None


def refresh(conn, days: int = CHECK_EVERY) -> int:
    """Check every company that is due. Returns how many were saved."""
    due = [(cik, *db.company_known(conn, cik)) for cik in db.companies_to_check(conn, days)]
    saved = 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        for found in pool.map(try_look_up, due):
            if found:
                db.save_company(conn, *found)   # one at a time, so a stopped run keeps what it has
                saved += 1
    if saved:
        db.mark_unsent(conn)
    return saved


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=CHECK_EVERY, help="check companies last checked more than this many days ago")
    args = parser.parse_args()
    with db.connect() as conn:
        db.init_schema(conn)
        print(f"{refresh(conn, args.days)} companies checked")
        print(f"{value.refresh(conn)} companies with a new price comparison")


if __name__ == "__main__":
    main()
