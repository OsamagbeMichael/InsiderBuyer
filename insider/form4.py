"""Turn one Form 4 filing into rows: one dict per transaction line.

A Form 4 is XML ("ownershipDocument") wrapped inside a .txt between <XML> and </XML>.
The parts we use:
  issuer            -> which company
  reportingOwner    -> who traded and their role (officer, director)
  nonDerivativeTransaction -> each trade: date, code (P = open-market buy), shares, price
"""
import re
import xml.etree.ElementTree as ET

_XML_BLOCK = re.compile(r"<XML>\s*(.*?)\s*</XML>", re.S)


def _text(node, path: str) -> str | None:
    """Text at `path` under `node`, or None. Form 4 values often sit in a <value> child."""
    found = node.find(path)
    if found is None:
        return None
    value = found.find("value")
    text = (value if value is not None else found).text
    return text.strip() if text and text.strip() else None


def _num(node, path: str) -> float | None:
    raw = _text(node, path)
    try:
        return float(raw.replace(",", "")) if raw else None
    except ValueError:
        return None


def _flag(node, path: str) -> bool:
    return (_text(node, path) or "").lower() in ("1", "true")


def parse(filing_text: str, accession: str, filed_on: str) -> list[dict]:
    match = _XML_BLOCK.search(filing_text)
    if not match:
        return []
    doc = ET.fromstring(match.group(1))

    issuer = doc.find("issuer")
    issuer_cik = _text(issuer, "issuerCik").lstrip("0")
    company = _text(issuer, "issuerName")
    ticker = (_text(issuer, "issuerTradingSymbol") or "").upper()
    if ticker in ("", "NONE", "N/A", "NA"):  # some filers type "None" when there is no ticker
        ticker = None

    # Why only the first owner: when one Form 4 lists several owners (a fund and its
    # manager, say), they report the SAME shares. Counting each would fake a cluster.
    owner = doc.find("reportingOwner")
    rel = owner.find("reportingOwnerRelationship")
    is_officer = _flag(rel, "isOfficer")
    is_director = _flag(rel, "isDirector")
    plan = _text(doc, "aff10b5One")  # the 10b5-1 box: was this trade scheduled in advance?
    planned = None if plan is None else plan.lower() in ("1", "true")
    title = _text(rel, "officerTitle") or ("Director" if is_director else None)
    if not title and _flag(rel, "isTenPercentOwner"):
        title = "10% owner"

    rows = []
    for i, tx in enumerate(doc.iterfind("nonDerivativeTable/nonDerivativeTransaction")):
        shares = _num(tx, "transactionAmounts/transactionShares")
        # Why [:10]: some filers append a timezone, e.g. "2026-11-16-05:00".
        traded = (_text(tx, "transactionDate") or "")[:10]
        # Filers mistype years ("0023-06-23"). ISO dates compare correctly as plain text.
        # A blank code means we can't tell a purchase from a gift, so that line is dropped and the rest kept.
        code = _text(tx, "transactionCoding/transactionCode")
        if shares is None or not code or not "2000" < traded <= filed_on:
            continue
        rows.append(
            {
                "accession": accession,
                "line_no": i,
                "market": "US",
                "currency": "USD",
                "planned": planned,
                "issuer_cik": issuer_cik,
                "ticker": ticker,
                "company": company,
                "insider_cik": _text(owner, "reportingOwnerId/rptOwnerCik").lstrip("0"),
                "insider_name": _text(owner, "reportingOwnerId/rptOwnerName"),
                "title": title,
                "is_officer": is_officer,
                "is_director": is_director,
                "trade_date": traded,
                "code": code,
                "shares": shares,
                "price": _num(tx, "transactionAmounts/transactionPricePerShare"),
                "shares_after": _num(tx, "postTransactionAmounts/sharesOwnedFollowingTransaction"),
                "filed_on": filed_on,
            }
        )
    return rows
