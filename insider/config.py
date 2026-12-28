"""Every setting in one place. Change the rules here, not inside the code."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# SEC rule: say who you are. Set it in .env (see .env.example).
SEC_USER_AGENT = os.environ.get("SEC_USER_AGENT", "")
DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://insider:insider_local_only@localhost:5434/insider"
)

# The hosted database the public website reads. Empty = the site isn't online, so nothing is sent.
ONLINE_DATABASE_URL = os.environ.get("ONLINE_DATABASE_URL", "")
# Countries shown online. Nigeria is off unless .env adds it: the exchange's terms ask for written permission to republish.
ONLINE_MARKETS = [m.strip() for m in os.environ.get("ONLINE_MARKETS", "US,CA").split(",") if m.strip()]

# SEC allows 10 requests a second. Stay under it so we are never blocked.
REQUESTS_PER_SECOND = 8

# Raw filings are saved here, so a re-run never downloads the same file twice.
CACHE_DIR = ROOT / "data" / "cache"

# What counts as a cluster.
WINDOW_DAYS = 7  # buys within this many days of each other count as "the same time"
MIN_INSIDERS = 3  # at least this many different people
MIN_VALUE_PER_BUY = 10_000  # ignore token buys below this many dollars

# The three views in the dashboard. "small" is the token-buy cut-off in that market's own money.
MARKETS = {
    "US": {"name": "United States", "symbol": "$", "small": MIN_VALUE_PER_BUY},
    "CA": {"name": "Canada (US-listed)", "symbol": "$", "small": MIN_VALUE_PER_BUY},
    "NG": {"name": "Nigeria", "symbol": "₦", "small": 1_000_000},  # a judgement call, tune it in the sidebar
}
