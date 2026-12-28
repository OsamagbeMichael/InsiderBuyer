from unittest.mock import MagicMock

import pytest

from insider import config, send


def test_an_empty_list_never_wipes_the_live_site():
    local, online = MagicMock(), MagicMock()
    local.execute.return_value.fetchall.return_value = []
    with pytest.raises(ValueError):
        send.send(local, online, ["US"])
    online.transaction.assert_not_called()


def test_nigeria_stays_home_unless_it_is_switched_on():
    assert "NG" not in config.ONLINE_MARKETS


def test_refuses_to_send_to_the_local_database(monkeypatch):
    monkeypatch.setattr(config, "ONLINE_DATABASE_URL", config.DATABASE_URL)
    with pytest.raises(SystemExit):
        send.main()
