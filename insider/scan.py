"""Scanned Nigerian notices: an AI model reads the picture, then plain code decides whether to believe it.

A scan is a photo of a page, so there is no text to search. Apple's Vision model (built into macOS, free,
nothing leaves the computer) turns the picture into words. Those words then go through the same rules as
every other notice in ngx.py, plus stricter ones here, because a misread digit looks just like a real one.
"""
import io
import re
import sys
from datetime import date
from difflib import SequenceMatcher

import pypdfium2 as pdfium

from insider import config, ngx

MAX_PAGES = 3      # a notice is one or two pages. Anything longer is some other document
SCALE = 200 / 72   # draw pages at 200 dots per inch


class ReaderBusy(RuntimeError):
    """The Mac's reader failed, not the notice. Nothing is saved, so the next run tries again."""


def page_images(data: bytes) -> list:
    pdf = pdfium.PdfDocument(data)
    if len(pdf) > MAX_PAGES:
        raise ngx.NeedsReview(f"scan has {len(pdf)} pages, too long for a notice")
    return [page.render(scale=SCALE).to_pil().convert("RGB") for page in pdf]


def available() -> bool:
    return sys.platform == "darwin"


def words(image) -> list[tuple]:
    """Every piece of text on the page as (text, left, middle, height, slope), measured in page widths."""
    import objc
    import Vision   # only exists on a Mac, so it is loaded only when a scan needs reading
    from Foundation import NSData

    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    raw, tall, out = buffer.getvalue(), image.height / image.width, []
    with objc.autorelease_pool():   # give the memory back after every page, or the reader dies after about 100
        request = Vision.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        request.setUsesLanguageCorrection_(False)   # it would "correct" Nigerian names into English words
        handler = Vision.VNImageRequestHandler.alloc().initWithData_options_(
            NSData.dataWithBytes_length_(raw, len(raw)), None)
        ok, error = handler.performRequests_error_([request], None)
        if not ok:
            raise ReaderBusy(str(error)[:120])
        for seen in request.results() or []:
            a, b, c = seen.topLeft(), seen.topRight(), seen.bottomLeft()
            run = b.x - a.x
            out.append((str(seen.topCandidates_(1)[0].string()), a.x, (1 - (a.y + c.y) / 2) * tall,
                        abs(a.y - c.y) * tall, -(b.y - a.y) * tall / run if run > 0.1 else None))
    return out


def rows(found: list) -> str:
    """Put the pieces back into reading order: straighten the page, then go line by line, left to right."""
    slopes = sorted(s for *_, s in found if s is not None)
    tilt = slopes[len(slopes) // 2] if slopes else 0
    pieces = sorted((y - tilt * x, x, h, text) for text, x, y, h, _ in found)
    lines: list[list] = []
    for y, x, h, text in pieces:
        if lines and y - lines[-1][0][0] < 0.5 * h:
            lines[-1].append((y, x, text))
        else:
            lines.append([(y, x, text)])
    return "\n".join(" ".join(t for _, _, t in sorted(line, key=lambda p: p[1])) for line in lines)


def read_text(data: bytes, accession: str) -> str:
    """The words in a scan. Saved after the first read, because reading a page takes about a second."""
    saved = config.ROOT / "data" / "ngx-scan-text" / f"{accession.removeprefix('NGX-')}.txt"
    if saved.exists():
        return saved.read_text()
    if not available():
        raise ngx.NeedsReview(ngx.SCANNED)
    text = "\n".join(rows(words(image)) for image in page_images(data))
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_text(text)
    return text


_MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
_LOOKALIKES = str.maketrans("аАсСеЕоОрР", "aAcCeEoOpP")   # Cyrillic letters that look Latin

# Layout repairs, applied in order. They only move or rename labels; no number is ever changed,
# except the letter O standing where a zero must be.
_REPAIRS = [(re.compile(pattern, re.I | re.M), new) for pattern, new in [
    # The small raised "th" in 5th June comes out as 5* or 5". Only known shapes: "2gth" is a misread 29th, so leave it.
    (rf"\b(\d{{1,2}})\s?(?:st|nd|rd|th|\"?h|[*°\"'“”™®]{{1,2}})\.?,?\s+(?=(?:of\s+)?(?:{_MONTHS})[a-z]*)", r"\1 "),
    (r"(?<=[\d,.])o(?=[\d,.o]|\b)", "0"),
    (r"\bNo\.(?=\d)", "N0."),
    # Item letters and numbers land on the wrong line. Drop them all, then number the headings ourselves.
    (r"^\s*(?:[a-f†][).}\]]?|\d[.)])\s+(?=\D)", ""),
    (r"^\s*(?:[a-f†][).}\]]?|\d[.)]?)\s*$\n?", ""),
    (r"^\W*reason for the notification", "2. Reason for the notification"),
    (r"^\W*details of the issuer", "3. Details of the issuer"),
    (r"aggregated? information", "Aggregate information"),
    (r"^AGGREGATE\s*\nINFORMATION", "Aggregate information"),
    (r"dates of (?:the )?transactions?", "Date of Transaction"),
    # A narrow column splits the label around its value.
    (r"^price\(?s?\)? and (.*)\n(.*?)volume\s*\(s\)", r"Price(s) and volume(s) \1 \2"),
    (r"^price\s*\(s\) and (?=NGN|N\d)", "Price(s) and volume(s) "),
    (r"^nat[uo]re of", "Nature of"),
    (r"^place of (?!(?:the )?transaction)", "Place of Transaction "),
    # The value sits slightly higher than its label.
    (r"^(?:[a-f]\)\s*)?([\d,]+ (?:units|shares)(?: at)?)\s*\n(price\s*\(s\) and volume\s*\(s\))", r"\2 \1"),
]]


def tidy(text: str) -> str:
    """Put a scan's words back into the layout ngx.py expects."""
    text = text.translate(_LOOKALIKES)
    for pattern, new in _REPAIRS:
        text = pattern.sub(new, text)
    return text


def parse(text: str, accession: str, symbol: str, company: str, filed_on: date) -> dict:
    """One trade from a scan. Same rules as a normal notice, and the numbers must be proved twice."""
    text = tidy(text)
    try:
        trade = ngx.parse(text, accession, symbol, company, filed_on)
    except ngx.NeedsReview as err:
        raise ngx.NeedsReview(f"scan: {err}") from None
    listed, total = ngx.number_sections(text)
    if not ngx._volumes(listed):   # when there are some, ngx.parse has already checked they add up
        raise ngx.NeedsReview("scan: share count could not be checked against a second number")
    if trade["code"] != "A":
        # The price must also be printed beside the total. Any currency sign may be missing there.
        # One price must match exactly. An average of several may be rounded, so it gets 2%.
        prices = ngx.prices_in(listed)
        slack = 0.02 if len(set(prices)) > 1 else 0.0001
        printed = [ngx._number(n) for n in re.findall(ngx._NUM, total)]
        expected = trade["price"] if len(set(prices)) > 1 else next(iter(prices), None)
        if expected is None or not any(abs(p - expected) <= slack * expected for p in printed):
            raise ngx.NeedsReview("scan: price could not be checked against a second number")
    return trade


def same_person(name: str, known: list[str]) -> str | None:
    """The spelling we already have for this person, if the scan is only a letter or two away from it.
    Otherwise one misread letter would turn one buyer into two, and two buyers can make a false cluster."""
    key = ngx.person_key(name)
    close = [(SequenceMatcher(None, key, ngx.person_key(k)).ratio(), k) for k in known]
    best = max(close, default=(0, None))
    return best[1] if best[0] >= 0.9 else None
