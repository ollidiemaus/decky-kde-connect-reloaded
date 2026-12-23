"""When KDE Connect runs: Mode, running games, and Game Mode or Desktop Mode."""

import itertools

import pytest
from conftest import HADES, WOW


def test_a_fresh_install_is_off(deck):
    deck.backend.supervise()
    state = deck.state()
    assert state["mode"] == "off"
    assert state["linked_games"] == []
    assert state["running"] is False
    assert state["reason"] == "Off: the Mode is Off"
    assert deck.daemon is None


def test_always_on_starts_kde_connect_on_steams_display(deck):
    deck.game_mode(display=":3")
    assert deck.backend.set_mode("always_on")["ok"]
    assert deck.daemon == "plugin"
    assert deck.read("daemon")["display"] == ":3"
    state = deck.state()
    assert state["running"] is True
    assert state["reason"] == "On: the Mode is Always on"


# Written out rather than computed: (Mode, running games, in Game Mode) -> runs?
SHOULD_RUN = {
    ("always_on", (), True),
    ("always_on", ("WoW",), True),
    ("always_on", ("Hades",), True),
    ("always_on", ("WoW", "Hades"), True),
    ("linked_games", ("WoW",), True),
    ("linked_games", ("WoW", "Hades"), True),
}


@pytest.mark.parametrize(
    "mode, playing, in_game_mode",
    list(itertools.product(
        ("off", "linked_games", "always_on"),
        ((), ("WoW",), ("Hades",), ("WoW", "Hades")),
        (True, False),
    )),
)
def test_every_combination(deck, mode, playing, in_game_mode):
    """WoW is linked, Hades isn't."""
    if not in_game_mode:
        deck.desktop_mode()
    deck.use(mode, WOW)
    deck.play(*[{"WoW": WOW, "Hades": HADES}[name] for name in playing])
    expected = (mode, playing, in_game_mode) in SHOULD_RUN
    assert deck.daemon == ("plugin" if expected else None)
    assert deck.state()["running"] is expected
    deck.wait(20)
    assert deck.daemon == ("plugin" if expected else None)
    assert deck.read("starts") == (1 if expected else 0)


def test_picking_off_stops_kde_connect_at_once(deck):
    deck.use("always_on")
    deck.use("off")
    assert deck.daemon is None


def test_an_unknown_mode_is_refused(deck):
    deck.use("always_on")
    result = deck.backend.set_mode("sometimes")
    assert result["ok"] is False
    assert deck.state()["mode"] == "always_on"


def test_supervision_starts_kde_connect_after_a_reboot(deck):
    deck.use("always_on")
    deck.daemon_dies()
    deck.set(displays={})  # Game Mode isn't up yet when Decky loads the plugin
    deck.backend = deck.new_backend()
    deck.wait(10)
    assert deck.daemon is None
    deck.game_mode()
    deck.wait(5)
    assert deck.daemon == "plugin"


def test_leaving_game_mode_stops_the_plugins_daemon(deck):
    deck.use("always_on")
    deck.desktop_mode()
    deck.wait(5)
    assert deck.daemon is None
    assert deck.state()["reason"] == "Off: the Deck isn't in Game Mode"


def test_a_round_trip_through_desktop_mode(deck):
    deck.use("always_on")
    deck.desktop_mode()
    deck.wait(5)
    deck.game_mode()
    deck.wait(5)
    assert deck.daemon == "plugin"


@pytest.mark.parametrize("mode", ["off", "linked_games", "always_on"])
def test_desktop_modes_own_daemon_is_left_alone(deck, mode):
    deck.desktop_mode()
    deck.desktop_daemon()
    deck.use(mode, WOW)
    deck.play(WOW)
    deck.wait(10)
    deck.use("off")
    deck.backend.shut_down()
    assert deck.daemon == "other"
    assert deck.read("starts") == 0


def test_game_mode_replaces_a_daemon_left_over_from_the_desktop(deck):
    deck.desktop_daemon()
    deck.use("always_on")
    assert deck.daemon == "plugin"


def test_no_gamescope_file_means_not_in_game_mode(deck):
    (deck.runtime / "gamescope-environment").unlink()
    deck.use("always_on")
    assert deck.daemon is None


def test_a_stale_file_naming_a_dead_display_means_not_in_game_mode(deck):
    deck.set(displays={})
    deck.use("always_on")
    assert deck.daemon is None
    assert deck.state()["problem"] is None


def test_shutting_down_stops_kde_connect_for_good(deck):
    deck.use("always_on")
    deck.backend.shut_down()
    assert deck.daemon is None
    deck.wait(20)
    deck.backend.set_mode("always_on")
    assert deck.daemon is None
