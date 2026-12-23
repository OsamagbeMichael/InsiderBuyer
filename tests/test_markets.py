"""Checks for the SEC history loader and the Canadian tagger."""
import io
import zipfile

from insider.bulk import quarters, to_trades
from insider.issuers import country_of


def test_quarters_cross_the_year():
    assert quarters("2025q3", "2026q1") == ["2025q3", "2025q4", "2026q1"]


def test_bulk_keeps_real_trades_and_one_owner():
    tables = {
        "SUBMISSION.tsv": "ACCESSION_NUMBER\tFILING_DATE\tDOCUMENT_TYPE\tISSUERCIK\tISSUERNAME\tISSUERTRADINGSYMBOL\tAFF10B5ONE\n"
                          "a1\t31-JUL-2026\t4\t0000123\tACME\tnone\t1\n",
        "REPORTINGOWNER.tsv": "ACCESSION_NUMBER\tRPTOWNERCIK\tRPTOWNERNAME\tRPTOWNER_RELATIONSHIP\tRPTOWNER_TITLE\n"
                              "a1\t0009\tDoe Jane\tDirector,Officer\tCFO\na1\t0010\tDoe Trust\tTenPercentOwner\t\n",
        "NONDERIV_TRANS.tsv": "ACCESSION_NUMBER\tTRANS_DATE\tTRANS_CODE\tTRANS_SHARES\tTRANS_PRICEPERSHARE\tSHRS_OWND_FOLWNG_TRANS\n"
                              "a1\t30-JUL-2026\tP\t100\t2.5\t900\n"      # kept
                              "a1\t30-JUL-2026\tF\t50\t2.5\t850\n"       # tax withholding: dropped
                              "a1\t30-AUG-2026\tP\t10\t2.5\t860\n",      # after the filing date: dropped
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in tables.items():
            z.writestr(name, text)
    df = to_trades(buf.getvalue())
    assert len(df) == 1
    row = df.iloc[0]
    assert (row.issuer_cik, row.insider_name, row.title, row.shares) == ("123", "Doe Jane", "CFO", 100)
    assert row.is_officer and row.is_director and row.planned
    assert row.ticker != row.ticker or row.ticker is None   # "none" became blank (NaN is not equal to itself)


def test_country_uses_the_head_office_first():
    assert country_of({"addresses": {"business": {"stateOrCountry": "", "countryCode": "A6"}}}) == "CA"
    assert country_of({"addresses": {"business": {"stateOrCountry": "NY"}}, "stateOfIncorporation": "Z4"}) == "US"
    assert country_of({"stateOfIncorporation": "A1"}) == "CA"
    assert country_of({}) is None
