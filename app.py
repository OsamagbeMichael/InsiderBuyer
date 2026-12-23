"""Dashboard: uv run --env-file .env streamlit run app.py

Streamlit reruns this whole file top to bottom every time you move a slider.
That is why the data loads sit in @st.cache_data functions: they run once, not on every click.
"""
import pandas as pd
import streamlit as st

from insider import config, db
from insider.clusters import find_clusters, since_date

st.set_page_config(page_title="Insider cluster buys", layout="wide")
st.title("Insider cluster buys")
st.caption(
    "Several officers or directors of one company buying their own stock on the open market "
    "within a few days. Sources: SEC Form 4 filings and NGX insider notices. A signal to research, not advice to trade."
)


@st.cache_data(ttl=600)
def load_buys(lookback: int, market: str) -> pd.DataFrame:
    with db.connect() as conn:
        return db.open_market_buys(conn, since_date(lookback), market)


@st.cache_data(ttl=600)
def load_stats(filed_in: str) -> dict:
    with db.connect() as conn:
        row = db.read_df(conn, "SELECT count(*) AS filings, min(filed_on) AS first, max(filed_on) AS last, "
                               "count(*) FILTER (WHERE status = 'review') AS review "
                               "FROM filings WHERE market = %s", (filed_in,))
    return row.iloc[0].to_dict()


@st.cache_data(ttl=600)
def load_review() -> pd.DataFrame:
    with db.connect() as conn:
        return db.read_df(conn, "SELECT filed_on, issuer_cik AS company, note AS reason, url FROM filings "
                                "WHERE status = 'review' ORDER BY filed_on DESC")


with st.sidebar:
    market = st.radio("Market", list(config.MARKETS), format_func=lambda m: config.MARKETS[m]["name"])
    rules = config.MARKETS[market]
    money = f"{rules['symbol']}%,.0f"
    st.header("Cluster rules")
    lookback = st.slider("Look back (days)", 7, 365, 60)
    window = st.slider("Same time = within (days)", 1, 30, config.WINDOW_DAYS)
    min_insiders = st.slider("Different insiders, at least", 2, 6, config.MIN_INSIDERS)
    min_value = st.number_input(f"Ignore buys under ({rules['symbol']})", 0, None, rules["small"], step=rules["small"] // 2,
                                key=f"min_{market}")
    hide_offerings = st.checkbox("Hide likely share sales", True,
                                 help="Everyone paid one identical price on one day. Usually an IPO or private "
                                      "placement, not insiders each choosing to buy.")
    stats = load_stats("NG" if market == "NG" else "US")
    st.caption(f"{stats['filings']:,} filings stored, filed {stats['first']} to {stats['last']}.")

if market == "CA":
    st.info("**Partial view.** These are Canadian companies that also report to the US SEC. Companies that file "
            "only in Canada (SEDI) are not here: SEDI blocks automated access.")
elif market == "NG":
    st.info(f"Read from NGX notices, which are PDFs. {stats['review']:,} of {stats['filings']:,} could not be read "
            "with confidence, so they are listed at the bottom for a person to check, not guessed.")

buys = load_buys(lookback, market)

try:
    clusters = find_clusters(buys, window, min_insiders, min_value)
    if hide_offerings:
        clusters = clusters[~clusters["likely_offering"].astype(bool)].reset_index(drop=True)
except NotImplementedError:
    st.warning(
        "**Your piece is not written yet.** `cluster_windows` in `insider/clusters.py` finds the clusters. "
        "Write it until `uv run pytest tests/test_clusters.py` passes, then refresh. "
        "Below are the raw open-market buys in the meantime."
    )
    clusters = None

c1, c2, c3 = st.columns(3)
c1.metric("Open-market insider buys", f"{len(buys):,}")
c2.metric("Companies with buys", f"{buys['issuer_cik'].nunique() if not buys.empty else 0:,}")
c3.metric("Clusters", "—" if clusters is None else f"{len(clusters):,}")

if clusters is not None:
    st.subheader("Clusters")
    if clusters.empty:
        st.info("No clusters with these rules. Try a longer look-back or a wider window.")
    else:
        st.dataframe(
            clusters.drop(columns=["issuer_cik", "currency", "likely_offering"]),
            hide_index=True,
            use_container_width=True,
            column_config={
                "total_value": st.column_config.NumberColumn("Total bought", format=money),
                "n_insiders": st.column_config.NumberColumn("Insiders"),
                "same_price": st.column_config.CheckboxColumn(
                    "Same price?", help="Everyone paid exactly the same price. Look closer: the deal may have been arranged."),
                "window_start": "From",
                "window_end": "To",
            },
        )
        pick = st.selectbox(
            "Look inside a cluster",
            clusters.index,
            format_func=lambda i: f"{clusters.at[i, 'ticker'] or clusters.at[i, 'company']} "
            f"({clusters.at[i, 'window_start']})",
        )
        chosen = clusters.loc[pick]
        detail = buys[
            (buys["issuer_cik"] == chosen["issuer_cik"])
            & (buys["trade_date"].dt.date >= chosen["window_start"])
            & (buys["trade_date"].dt.date <= chosen["window_end"])
        ]
        st.dataframe(
            detail[["trade_date", "insider_name", "title", "shares", "price", "value", "filed_on", "url"]],
            hide_index=True,
            use_container_width=True,
            column_config={
                "trade_date": st.column_config.DateColumn("Traded"),
                "price": st.column_config.NumberColumn(format=f"{rules['symbol']}%.2f"),
                "value": st.column_config.NumberColumn(format=money),
                "url": st.column_config.LinkColumn("Source", display_text="Open filing"),
            },
        )

st.subheader("All open-market buys")
if buys.empty:
    st.info("No buys stored for this market and period. The README lists the command that loads each market.")
else:
    st.dataframe(
        buys.drop(columns=["issuer_cik", "insider_cik", "accession", "currency"]).sort_values("trade_date", ascending=False),
        hide_index=True,
        use_container_width=True,
        column_config={
            "trade_date": st.column_config.DateColumn("Traded"),
            "price": st.column_config.NumberColumn(format=f"{rules['symbol']}%.2f"),
            "value": st.column_config.NumberColumn(format=money),
                "url": st.column_config.LinkColumn("Source", display_text="Open filing"),
        },
    )

if market == "NG":
    st.subheader("Needs a person to check")
    st.dataframe(load_review(), hide_index=True, use_container_width=True,
                 column_config={"url": st.column_config.LinkColumn("Source", display_text="Open PDF")})
