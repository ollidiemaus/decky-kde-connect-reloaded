"""Linked games, and what is remembered across a Decky restart."""

import pytest
from conftest import HADES, WOW


def test_a_linked_game_turns_kde_connect_on_and_its_exit_off(deck):
    deck.use("linked_games", WOW)
    assert deck.state()["reason"] == "Off: no Linked game is running"
    deck.play(WOW)
    assert deck.daemon == "plugin"
    state = deck.state()
    assert state["reason"] == "On: WoW is running"
    assert state["linked_games"] == [{**WOW, "running": True}]
    deck.play()
    assert deck.daemon is None
    assert deck.state()["linked_games"] == [{**WOW, "running": False}]


def test_kde_connect_stays_on_until_the_last_linked_game_exits(deck):
    deck.use("linked_games", WOW, HADES)
    deck.play(WOW, HADES)
    assert deck.state()["reason"] == "On: WoW, Hades are running"
    deck.play(HADES)
    assert deck.daemon == "plugin"
    assert deck.read("starts") == 1
    deck.play()
    assert deck.daemon is None


def test_linking_a_running_game_turns_kde_connect_on_at_once(deck):
    deck.use("linked_games")
    assert deck.state()["reason"] == "Off: no game is linked yet"
    deck.play(WOW)
    assert deck.daemon is None
    deck.backend.set_linked_games([WOW])
    assert deck.daemon == "plugin"


def test_unlinking_the_only_running_game_turns_kde_connect_off_at_once(deck):
    deck.use("linked_games", WOW, HADES)
    deck.play(WOW)
    deck.backend.set_linked_games([HADES])
    assert deck.daemon is None


def test_a_game_cant_be_linked_twice(deck):
    deck.use("linked_games", WOW, HADES, {**WOW, "name": "WoW again"})
    assert [g["name"] for g in deck.state()["linked_games"]] == ["WoW", "Hades"]


def test_linked_games_are_kept_when_the_mode_changes(deck):
    deck.use("linked_games", WOW)
    for mode in ("off", "always_on", "linked_games"):
        deck.backend.set_mode(mode)
    assert deck.state()["linked_games"] == [{**WOW, "running": False}]


def test_running_games_are_forgotten_when_game_mode_ends(deck):
    deck.use("linked_games", WOW)
    deck.play(WOW)
    deck.desktop_mode()
    deck.wait(5)
    deck.game_mode()
    deck.wait(5)
    assert deck.daemon is None


@pytest.mark.parametrize("games", [None, "WoW", ["WoW"], [{"name": "WoW"}], [{"app_id": "1"}],
                                   [{"app_id": 0}], [{"app_id": True}]])
def test_rejected_linked_games_change_nothing(deck, games):
    deck.use("linked_games", WOW)
    assert deck.backend.set_linked_games(games)["ok"] is False
    assert deck.state()["linked_games"] == [{**WOW, "running": False}]


@pytest.mark.parametrize("app_ids", [None, 5, ["5"], [None], [-1]])
def test_rejected_running_games_change_nothing(deck, app_ids):
    deck.use("linked_games", WOW)
    deck.play(WOW)
    assert deck.backend.report_running_games(app_ids)["ok"] is False
    assert deck.daemon == "plugin"


def test_settings_survive_a_new_backend_but_running_games_dont(deck):
    deck.use("linked_games", WOW)
    deck.play(WOW)
    deck.backend = deck.new_backend()
    state = deck.state()
    assert state["mode"] == "linked_games"
    assert state["linked_games"] == [{**WOW, "running": False}]


def test_a_decky_restart_mid_game_ends_with_kde_connect_on(deck):
    deck.use("linked_games", WOW)
    deck.play(WOW)
    deck.backend.shut_down()
    deck.backend = deck.new_backend()
    deck.backend.supervise()
    deck.play(WOW)
    assert deck.daemon == "plugin"


def test_a_new_backend_takes_over_a_daemon_that_is_already_running(deck):
    deck.use("always_on")
    deck.backend = deck.new_backend()
    deck.wait(20)
    assert deck.daemon == "plugin"
    assert deck.read("starts") == 1
    deck.use("off")
    assert deck.daemon is None


@pytest.mark.parametrize("text", [
    "",
    "not json",
    "[]",
    "{}",
    '{"mode": "sometimes", "linked_games": []}',
    '{"mode": ["off"], "linked_games": []}',
    '{"mode": "always_on", "linked_games": 5}',
    b"\xff\xfe",
])
def test_unreadable_settings_mean_off(deck, text):
    deck.use("always_on", WOW)
    (saved,) = deck.settings.iterdir()
    saved.write_bytes(text if isinstance(text, bytes) else text.encode())
    deck.backend = deck.new_backend()
    deck.backend.supervise()
    state = deck.state()
    assert (state["mode"], state["linked_games"]) == ("off", [])
    assert deck.daemon is None
    deck.use("always_on")
    assert deck.new_backend().get_state()["mode"] == "always_on"


def test_a_mode_that_cant_be_saved_isnt_used(deck):
    deck.settings.write_text("a file where the folder should be")
    result = deck.backend.set_mode("always_on")
    assert result["ok"] is False
    assert "saved" in result["message"]
    assert deck.state()["mode"] == "off"
    assert deck.daemon is None
