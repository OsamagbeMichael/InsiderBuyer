"""Checks for cluster_windows (your piece). Run: uv run pytest tests/test_clusters.py"""
from datetime import date

from insider.clusters import cluster_windows


def d(day: int, month: int = 1) -> date:
    return date(2026, month, day)


def test_three_insiders_in_a_week_is_a_cluster():
    buys = [(d(1), "A"), (d(5), "B"), (d(6), "C")]
    assert cluster_windows(buys, 7, 3) == [(d(1), d(6), {"A", "B", "C"})]


def test_same_person_buying_twice_counts_once():
    buys = [(d(1), "A"), (d(2), "A"), (d(3), "B")]
    assert cluster_windows(buys, 7, 3) == []


def test_buys_too_far_apart_are_not_a_cluster():
    buys = [(d(1), "A"), (d(10), "B"), (d(20), "C")]
    assert cluster_windows(buys, 7, 3) == []


def test_window_edge_is_inclusive():
    # Jan 8 is exactly 7 days after Jan 1, so it is inside the window.
    buys = [(d(1), "A"), (d(4), "B"), (d(8), "C")]
    assert cluster_windows(buys, 7, 3) == [(d(1), d(8), {"A", "B", "C"})]


def test_start_moves_on_when_first_buy_has_no_cluster():
    # Jan 1 A is alone. The cluster starts at Jan 10.
    buys = [(d(1), "A"), (d(10), "B"), (d(11), "C"), (d(12), "D")]
    assert cluster_windows(buys, 7, 3) == [(d(10), d(12), {"B", "C", "D"})]


def test_two_separate_clusters_do_not_overlap():
    buys = [
        (d(1), "A"), (d(2), "B"), (d(3), "C"),
        (d(1, 3), "A"), (d(2, 3), "D"), (d(4, 3), "E"),
    ]
    assert cluster_windows(buys, 7, 3) == [
        (d(1), d(3), {"A", "B", "C"}),
        (d(1, 3), d(4, 3), {"A", "D", "E"}),
    ]
