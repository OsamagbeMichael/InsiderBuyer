"""Nigeria: turn NGX "Notification of Share Dealing by Insiders" PDFs into rows.

The exchange lists every notice in a public JSON feed, but the trade itself is only in a PDF.
Each company lays its PDF out differently, yet all of them use the same labelled form:

  a) Name ... a) Position/status ... b) Nature of the transaction ... c) Price(s) and volume(s)
  d) Aggregate information ... e) Date of Transaction ... f) Place of Transaction

So we find the labels and read what sits between them. We never guess: if a field is missing or
the numbers disagree, the filing is saved with status 'review' and a reason, and no trade is stored.
"""
import io
import re
from datetime import date, datetime

from pypdf import PdfReader

BUY = re.compile(r"\b(p ?urchase[sd]?|buy(?:ing)?|bought|acqui\w+)\b", re.I)
SELL = re.compile(r"\b(s ?ales?|sell(?:ing)?|sold|dispos\w+)\b", re.I)  # some PDFs extract as "S ale"
# Shares received through a plan, gift or transfer are not a bet with the insider's own money.
NOT_A_BET = re.compile(
    r"crystal|vest|incentive|award|grant|option|bonus|gift|transfer|scheme|rights issue|scrip", re.I
)

# "Price(s) and volume(s)", "Volumes (s) and Price(s)", "Volume and price"...
_PRICE_LABEL = r"(?:price|volume)s?\s*(?:\(\s*s\s*\))?\s*and\s+(?:price|volume)s?\s*(?:\(\s*s\s*\))?"
_DATE_LABEL = r"date\s*(?:\(\s*s\s*\))?\s*of\s+(?:the\s+)?transact\s?i\s?on"
_NUM = r"\d[\d,]*(?:\.\d+)?"
_PRICE = re.compile(rf"(?:₦|NGN|=N=|#|\bN)\s*({_NUM})", re.I)
_VOLUME = re.compile(r"(?<![\d.,])(\d{1,3}(?:,\s?\d{3})+|\d+)(?![\d.,]*\d)")
_MONTH = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


class NeedsReview(ValueError):
    """The form could not be read with confidence. The message says why."""


def pdf_text(data: bytes) -> str:
    return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)


def person_key(name: str) -> str:
    """One key per person: 'OKPALA CHIBUZOR' and 'Mr. Chibuzor Okpala' both give 'chibuzor okpala'."""
    words = re.findall(r"[a-z]+", name.lower())
    titles = {"mr", "mrs", "ms", "miss", "dr", "prof", "chief", "engr", "sir", "alhaji", "alh", "otunba", "barr"}
    return " ".join(sorted(w for w in words if w not in titles))


def _between(text: str, start: str, end: str) -> str:
    m = re.search(start + r"(.*?)" + end, text, re.I | re.S)
    return m.group(1).strip(" :.-–") if m else ""


def _number(raw: str) -> float:
    return float(re.sub(r"[,\s]", "", raw))


def parse_date(raw: str) -> date | None:
    """First date in the text. Nigeria writes day first: 1/12/2026 is 1 December."""
    if m := re.search(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](20\d\d)\b", raw):
        day, month, year = map(int, m.groups())
    elif m := re.search(r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s*(?:of\s+)?([a-z]{3,9})\.?,?\s*(20\d\d)\b", raw, re.I):
        day, month, year = int(m[1]), _MONTH.get(m[2][:3].lower(), 0), int(m[3])
    elif m := re.search(r"\b([a-z]{3,9})\.?\s*(\d{1,2})(?:st|nd|rd|th)?\b.{0,20}?(20\d\d)\b", raw, re.I | re.S):
        day, month, year = int(m[2]), _MONTH.get(m[1][:3].lower(), 0), int(m[3])
    else:
        return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _volumes(text: str) -> list[float]:
    """Share counts. Prefer numbers labelled "units" or "shares": a long form runs onto a second
    page, and its footer (company number, phone) would otherwise be counted as shares."""
    text = re.sub(r"(\d),\s+(?=\d{3}\b)", r"\1,", text)   # "2, 800,000" -> "2,800,000"
    labelled = re.findall(rf"({_NUM})\s*(?:units?|shares?|ordinary)\b", text, re.I)
    if labelled:
        return [_number(v) for v in labelled]
    return [_number(v) for v in _VOLUME.findall(_PRICE.sub(" ", text)) if _number(v) >= 100]


def parse(text: str, accession: str, symbol: str, company: str, filed_on: date) -> dict:
    """One trade from one form. Raises NeedsReview instead of guessing."""
    if len(text.strip()) < 200:
        raise NeedsReview("scanned image: no text in the PDF")
    if len(re.findall(r"nature\s+of\s+(?:the\s+)?transaction", text, re.I)) > 2:
        raise NeedsReview("several transactions in one form")

    flat = re.sub(r"\s+", " ", text)
    # Some PDFs extract as "N81 1 . 2 0". Reading that as 81 would be a silent, wrong price.
    if re.search(r"\d\s[.,]\s?\d", _between(flat, _PRICE_LABEL, r"place\s+of")):
        raise NeedsReview("digits split apart in the PDF")
    name = _between(flat, r"details\s+of\s+(?:the\s+)?(?:of\s+)?(?:the\s+)?(?:director\s*/\s*insider|director|insider).{0,12}?\bname\b",
                    r"\b2\s*\.?\s*reason")
    position = _between(flat, r"position\s*/\s*status", r"(?:\bb\s*\)?\s*)?initial\s+notification")
    amendment = _between(flat, r"initial\s+notification\s*/\s*amendment", r"\b3\s*\.?\s*v?\s*details")
    nature = _between(flat, r".*nature\s+of\s+(?:the\s+)?transaction",
                      r"(?:\bc\s*\)?\s*)?" + _PRICE_LABEL)
    lines = _between(flat, _PRICE_LABEL,
                     r"(?:\bd\s*\)?\s*)?aggregate\s+information")
    total = _between(flat, r"aggregate\s+information", r"(?:\be\s*\)?\s*)?" + _DATE_LABEL)
    when = _between(flat, _DATE_LABEL, r"place\s+of\s+(?:the\s+)?transaction")

    if not name or len(name) > 90:
        raise NeedsReview("insider name not found")
    if re.search(r"\bamend", amendment, re.I):
        raise NeedsReview("amendment: check against the first notice")

    if NOT_A_BET.search(nature):
        code = "A"
    elif bool(BUY.search(nature)) == bool(SELL.search(nature)):
        raise NeedsReview(f"buy or sell unclear: {nature[:60]!r}")
    else:
        code = "P" if BUY.search(nature) else "S"

    traded = parse_date(when)
    if traded is None:
        raise NeedsReview(f"date not readable: {when[:40]!r}")
    if not 0 <= (filed_on - traded).days <= 400:
        raise NeedsReview(f"date {traded} does not fit a notice filed {filed_on}")

    totals, parts = _volumes(total), _volumes(lines)
    if not totals:
        raise NeedsReview("total volume not found")
    shares = totals[0]
    # The check that makes this trustworthy: the listed trades must add up to the stated total.
    # 0.1% of slack, because lines under 100 shares are too short to tell apart from other numbers.
    if parts and abs(sum(parts) - shares) > max(1, shares * 0.001):
        raise NeedsReview(f"lines add up to {sum(parts):,.0f}, form says {shares:,.0f}")

    prices = [_number(p) for p in _PRICE.findall(total)] or [_number(p) for p in _PRICE.findall(lines)]
    if not prices and code != "A":
        raise NeedsReview("price not found")
    if prices and max(prices) > 3 * min(prices):
        raise NeedsReview(f"prices disagree: {prices[:4]}")

    outsider = re.search(r"(substantial|majority)\s+shareholder", position, re.I) and not re.search(r"director", position, re.I)
    return {
        "accession": accession, "line_no": 0, "market": "NG", "currency": "NGN",
        "issuer_cik": f"NG:{symbol}", "ticker": symbol, "company": company,
        "insider_cik": person_key(name), "insider_name": name, "title": position[:120] or None,
        "is_director": bool(re.search(r"director|\bCEO\b", position, re.I)),
        "is_officer": not outsider, "planned": None,
        "trade_date": traded.isoformat(), "code": code, "shares": shares,
        "price": sum(prices) / len(prices) if prices else None,   # a range like N2.61-N2.66: use the middle
        "shares_after": None, "filed_on": filed_on.isoformat(),
    }


def created_date(raw: str) -> date:
    return datetime.fromisoformat(raw.replace("Z", "+00:00")).date()
