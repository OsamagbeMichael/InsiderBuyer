from datetime import date

import pytest

from insider import update


def test_looks_back_a_few_days_and_after_a_break_much_further():
    assert update.start_date(date(2026, 12, 24), date(2026, 12, 26)) == date(2026, 12, 20)
    assert update.start_date(date(2026, 10, 1), date(2026, 12, 26)) == date(2026, 9, 27)
    assert update.start_date(None, date(2026, 12, 26)) == date(2026, 11, 22)


@pytest.fixture
def world(monkeypatch):
    """A pretend database and two pretend sources, so no test touches the internet."""
    state = {"trades": 10, "published": 10, "publishes": 0}

    def rebuild():
        state["publishes"] += 1
        state["published"] = state["trades"]

    monkeypatch.setattr(update.db, "trade_count", lambda conn: state["trades"])
    monkeypatch.setattr(update.db, "published_trade_count", lambda conn: state["published"])
    monkeypatch.setattr(update.publish, "main", rebuild)
    monkeypatch.setattr(update.prices, "download", lambda: None)
    monkeypatch.setattr(update.companies, "refresh", lambda conn: 0)
    monkeypatch.setattr(update.value, "refresh", lambda conn: 0)
    monkeypatch.setattr(update, "update_us", lambda conn: 0)
    monkeypatch.setattr(update, "update_ng", lambda conn: 0)
    return state


def test_nothing_new_means_no_rebuild(world):
    assert update.run(None) is True
    assert world["publishes"] == 0


def test_one_broken_source_does_not_hold_back_the_other(world, monkeypatch):
    def broken(conn):
        raise ConnectionError("SEC is down")

    def nigeria(conn):
        world["trades"] += 1
        return 1

    monkeypatch.setattr(update, "update_us", broken)
    monkeypatch.setattr(update, "update_ng", nigeria)
    assert update.run(None) is False
    assert world["publishes"] == 1


def test_finishes_a_publish_that_was_cut_off(world):
    world["published"] = 7
    update.run(None)
    assert world["publishes"] == 1


def test_missing_prices_do_not_stop_the_list(world, monkeypatch):
    def broken():
        raise ConnectionError("SEC is down")

    world["published"] = 7
    monkeypatch.setattr(update.prices, "download", broken)
    assert update.run(None) is False
    assert world["publishes"] == 1
