"""A daemon that dies, won't start or isn't installed, and programs that don't answer."""

import time

from conftest import WOW


def test_kde_connect_not_installed(deck):
    deck.uninstall("kdeconnectd")
    deck.use("always_on")
    state = deck.state()
    assert state["running"] is False
    assert state["problem"] == "KDE Connect isn't installed on this system"
    assert state["reason"] == "Off: KDE Connect couldn't start"
    deck.wait(150)
    assert deck.failures == ["KDE Connect isn't installed on this system"]


def test_installing_kde_connect_later_is_picked_up(deck):
    deck.uninstall("kdeconnectd")
    deck.use("always_on")
    deck.install_kde_connect()
    deck.wait(60)
    assert deck.daemon == "plugin"
    assert deck.state()["problem"] is None


def test_a_failed_start_is_retried_with_waits_and_announced_once(deck):
    deck.set(on_start="fails")
    deck.use("always_on")
    assert "out of luck" in deck.state()["problem"]
    deck.wait(150)
    assert 3 <= deck.read("starts") <= 8
    assert len(deck.failures) == 1
    deck.set(on_start="works")
    deck.wait(60)
    assert deck.daemon == "plugin"
    assert deck.state()["problem"] is None


def test_a_daemon_that_dies_right_after_every_start_is_a_failed_start(deck):
    deck.set(on_start="dies")
    deck.use("always_on")
    deck.wait(150)
    assert 3 <= deck.read("starts") <= 8
    assert deck.failures == ["KDE Connect stopped right after it started"]
    assert deck.state()["problem"] == "KDE Connect stopped right after it started"


def test_a_daemon_that_dies_later_is_restarted_without_a_word(deck):
    deck.use("always_on")
    deck.wait(120)
    deck.daemon_dies()
    deck.wait(5)
    assert deck.daemon == "plugin"
    assert deck.failures == []
    assert deck.state()["problem"] is None


def test_a_new_run_of_failures_is_announced_again(deck):
    deck.set(on_start="fails")
    deck.use("always_on")
    deck.set(on_start="works")
    deck.wait(120)
    deck.set(on_start="fails")
    deck.daemon_dies()
    deck.wait(60)
    assert len(deck.failures) == 2


def test_picking_off_ends_a_run_of_failures(deck):
    deck.set(on_start="fails")
    deck.use("always_on")
    deck.use("off")
    assert deck.state()["problem"] is None
    starts = deck.read("starts")
    deck.use("always_on")
    assert deck.read("starts") == starts + 1
    assert len(deck.failures) == 2


def test_a_daemon_that_wont_stop_is_shown_and_tried_again(deck):
    deck.use("always_on")
    deck.set(on_stop="fails")
    deck.use("off")
    state = deck.state()
    assert state["running"] is True
    assert "out of luck" in state["problem"]
    assert state["reason"] == "On: KDE Connect couldn't be stopped"
    deck.set(on_stop="works")
    deck.wait(5)
    assert deck.daemon is None
    assert deck.state()["problem"] is None


def test_no_answer_about_game_mode_changes_nothing(deck):
    """A busy display must not cut a Device off or lose track of the games."""
    deck.use("linked_games", WOW)
    deck.play(WOW)
    deck.uninstall("xprop")
    deck.wait(10)
    assert deck.daemon == "plugin"
    assert deck.state()["linked_games"] == [{**WOW, "running": True}]


def test_a_display_that_refuses_once_changes_nothing(deck):
    deck.use("linked_games", WOW)
    deck.play(WOW)
    deck.display_refuses()
    deck.wait(5)
    deck.game_mode()
    deck.wait(5)
    assert deck.daemon == "plugin"
    assert deck.read("starts") == 1


def test_a_display_that_keeps_refusing_is_gone(deck):
    deck.use("linked_games", WOW)
    deck.play(WOW)
    deck.display_refuses()
    deck.wait(10)
    assert deck.daemon is None
    assert deck.state()["linked_games"] == [{**WOW, "running": False}]


def test_a_hung_display_doesnt_hold_up_unloading(deck):
    """Decky doesn't wait long for a plugin to unload."""
    deck.use("always_on")
    deck.display_hangs()
    before = time.monotonic()
    assert deck.backend.shut_down()["ok"]
    assert time.monotonic() - before < 2
    assert deck.daemon is None


def test_unloading_says_when_the_daemon_wont_stop(deck):
    deck.use("always_on")
    deck.set(on_stop="fails")
    result = deck.backend.shut_down()
    assert result["ok"] is False
    assert "out of luck" in result["message"]


def test_a_failed_start_before_the_frontend_loads_is_announced_once_it_has(deck):
    deck.use("always_on")
    deck.daemon_dies()
    deck.uninstall("kdeconnectd")
    deck.backend = deck.new_backend()
    deck.wait(30)
    assert deck.failures == []
    deck.play()
    deck.play(WOW)
    deck.wait(30)
    assert deck.failures == ["KDE Connect isn't installed on this system"]


def test_a_failure_that_is_over_when_the_frontend_loads_isnt_announced(deck):
    deck.use("always_on")
    deck.daemon_dies()
    deck.set(on_start="fails")
    deck.backend = deck.new_backend()
    deck.wait(5)
    deck.set(on_start="works")
    deck.wait(60)
    deck.play()
    assert deck.failures == []


def test_off_works_without_an_answer_about_game_mode(deck):
    deck.use("always_on")
    deck.uninstall("xprop")
    deck.use("off")
    assert deck.daemon is None
    assert deck.state()["problem"] is None


def test_a_missing_system_program_is_shown(deck):
    deck.uninstall("xprop")
    deck.use("always_on")
    state = deck.state()
    assert state["running"] is False
    assert "xprop" in state["problem"]


def test_programs_run_without_deckys_environment(deck, monkeypatch):
    leaked = {
        "LD_LIBRARY_PATH": "/tmp/_MEI123",
        "LD_PRELOAD": "",
        "PYTHONPATH": "/home/deck/homebrew",
        "_MEIPASS2": "/tmp/_MEI123",
        "DISPLAY": ":9",
        "WAYLAND_DISPLAY": "wayland-0",
    }
    for name, value in leaked.items():
        monkeypatch.setenv(name, value)
    deck.use("always_on")
    deck.state()
    deck.use("off")
    environments = deck.read("environments")
    assert set(environments) == {"xprop", "systemd-run", "systemctl", "busctl"}
    for environment in environments.values():
        assert not set(leaked) & set(environment)
        assert environment["XDG_RUNTIME_DIR"] == str(deck.runtime)
        assert environment["DBUS_SESSION_BUS_ADDRESS"] == f"unix:path={deck.runtime}/bus"
        assert environment["HOME"] == str(deck.home)
