"""Find clusters in what is stored, save new ones, and alert you.

    uv run --env-file .env python -m insider.detect --lookback 60

An alert is printed in the terminal and shown as a macOS notification.
Each cluster alerts once: the alerts table remembers which ones you have seen.
"""
import argparse
import subprocess
import sys

from insider import config, db
from insider.clusters import find_clusters, since_date


def notify(title: str, message: str) -> None:
    """macOS banner. Runs on your Mac only; nothing is sent anywhere."""
    if sys.platform != "darwin":
        return
    safe = lambda s: s.replace('"', "'")  # noqa: E731  quotes would break the AppleScript string
    subprocess.run(
        ["osascript", "-e", f'display notification "{safe(message)}" with title "{safe(title)}"'],
        check=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lookback", type=int, default=60, help="days of buys to scan (default 60)")
    parser.add_argument("--market", choices=config.MARKETS, default="US")
    args = parser.parse_args()

    with db.connect() as conn:
        buys = db.open_market_buys(conn, since_date(args.lookback), args.market)
        market = config.MARKETS[args.market]
        try:
            clusters = find_clusters(buys, min_value=market["small"])
            clusters = clusters[~clusters["likely_offering"].astype(bool)]
        except NotImplementedError:
            raise SystemExit(
                f"{len(buys)} buys stored, but cluster_windows (your piece) is not written yet.\n"
                "Write it in insider/clusters.py until `uv run pytest tests/test_clusters.py` passes."
            )
        db.save_alerts(conn, clusters)

        fresh = db.read_df(conn, "SELECT * FROM alerts WHERE NOT notified ORDER BY total_value DESC")
        for a in fresh.itertuples():
            name = a.ticker or a.company
            line = f"{a.n_insiders} insiders bought {'₦' if a.currency == 'NGN' else '$'}{float(a.total_value):,.0f} ({a.window_start} to {a.window_end})"
            print(f"ALERT {name}: {line}\n      {a.insiders}")
            notify(f"Insider cluster: {name}", line)
        conn.execute("UPDATE alerts SET notified = true WHERE NOT notified")
        conn.commit()

    print(f"{len(buys)} open-market buys scanned, {len(clusters)} clusters, {len(fresh)} new alerts.")


if __name__ == "__main__":
    main()
