"""What a company announced lately, and which big investors own it. Both come from its list of SEC filings.

Announcements are 8-K filings. Each one carries official item numbers, so nobody has to interpret the text.
Big investors must file a Schedule 13D or 13G when they own more than 5% of a company.
"""
import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta

from insider import edgar

DAYS = 90            # how far back "lately" goes
MOST_OWNERS = 10     # filings to open per company, newest first
FILING_URL = "https://www.sec.gov/Archives/edgar/data/{}/{}/{}"

# Official item number -> our name for it. Items that say nothing by themselves (7.01, 8.01, 9.01) are left out.
ITEMS = {
    "1.01": "agreement", "1.03": "bankruptcy", "1.05": "cyber", "2.01": "deal", "2.02": "results", "2.04": "debt", "2.05": "restructuring",
    "2.06": "writedown", "3.01": "listing", "3.02": "shares", "4.01": "auditor", "4.02": "accounts", "5.01": "control", "5.02": "people",
}
OFFERINGS = ("424B5", "424B4")   # the final paperwork for selling new shares or bonds


def filings(about: dict):
    recent = about["filings"]["recent"]
    return zip(recent["form"], recent["filingDate"], recent["accessionNumber"], recent["primaryDocument"], recent["items"])


def announcements(about: dict, today: date) -> dict | None:
    """{since, items: [{kind, date, url}]}, newest first. None for companies that don't file 8-Ks, such as most foreign ones."""
    since, found, files_them = (today - timedelta(days=DAYS)).isoformat(), [], False
    for form, filed, number, doc, items in filings(about):
        files_them = files_them or form == "8-K"
        if filed < since:
            continue
        kinds = [ITEMS[i] for i in items.split(",") if i in ITEMS] if form == "8-K" else ["offering"] if form in OFFERINGS else []
        url = FILING_URL.format(int(about["cik"]), number.replace("-", ""), doc)
        found += [{"kind": kind, "date": filed, "url": url} for kind in kinds]
    return {"since": since, "items": found} if files_them else None


# Votes-only and preferred shares. Owning all of a family's class B is not owning all of the company.
SIDE_CLASS = re.compile(r"\b(class|series) [b-z]\b|preferred|warrant", re.I)


def stake(xml: str, company: str) -> dict | None:
    """Who filed and the share of this company they own. One filing can name a fund, its manager and its boss,
    all for the same shares, so the largest stake stands for the whole filing.

    A company's list also holds the filings it made about OTHER companies (Emerson owning all of AspenTech), so the
    filing must name this company as its target."""
    root = ET.fromstring(xml.strip().encode())
    named = lambda node, *names: next((e.text.strip() for e in node.iter() if e.tag.split("}")[-1] in names and e.text), None)
    target = named(root, "issuerCIK", "issuerCik")
    if not target or int(target) != int(company) or SIDE_CLASS.search(named(root, "securitiesClassTitle") or ""):
        return None
    holders = []
    for node in root.iter():
        if node.tag.split("}")[-1] in ("reportingPersonInfo", "coverPageHeaderReportingPersonDetails"):
            name, percent = named(node, "reportingPersonName"), named(node, "percentOfClass", "classPercent")
            if name and percent:
                holders.append((float(percent.strip("% ")), name))
    if not holders:
        return None
    percent, name = max(holders, key=lambda h: h[0])   # max keeps the first of equals, usually the fund itself
    return {"filer": named(root, "cik"), "name": name, "percent": percent} if percent <= 100 else None


def owners(about: dict, known: list[dict] | None) -> list[dict]:
    """The newest filing from each big investor. Those who fell below 5% stay in the list, marked by their percent,
    so an old filing can't bring them back."""
    seen, latest = {o["url"]: o for o in known or []}, {}
    wanted = [f for f in filings(about) if f[0].startswith("SCHEDULE 13")][:MOST_OWNERS]   # typed-in ones, since December 2024
    for form, filed, number, doc, _ in wanted:
        url = FILING_URL.format(int(about["cik"]), number.replace("-", ""), doc)
        found = seen.get(url)
        if not found:
            page = edgar._get(FILING_URL.format(int(about["cik"]), number.replace("-", ""), "primary_doc.xml"))
            try:
                found = page and stake(page.text, about["cik"])
            except (ET.ParseError, ValueError):
                found = None   # unreadable, so left out
            if not found:
                continue
            found |= {"filed": filed, "url": url}
        latest.setdefault(found["filer"], found)
    return list(latest.values())
