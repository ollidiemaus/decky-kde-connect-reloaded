"""Fixtures: a pretend Deck in a temporary folder.

The backend runs for real; only the SteamOS programs it calls are replaced, by
the stand-ins in stand_ins.py. Tests act through the backend and look at what a
user could see: the reported state, and whether a daemon runs.
"""

import json
import sys
from pathlib import Path

import pytest

from kde_connect import Backend

STAND_INS = Path(__file__).with_name("stand_ins.py")
PROGRAMS = ("xprop", "systemd-run", "systemctl", "busctl")

WOW = {"app_id": 3000000001, "name": "WoW"}
HADES = {"app_id": 1145360, "name": "Hades"}


class Deck:
    def __init__(self, tmp_path):
        self.bin = tmp_path / "bin"
        self.settings = tmp_path / "settings"
        self.runtime = tmp_path / "run"
        self.home = tmp_path / "home"
        for folder in (self.bin, self.runtime, self.home):
            folder.mkdir()
        self._file = tmp_path / "deck.json"
        self._file.write_text(json.dumps({
            "displays": {},
            "daemon": None,
            "starts": 0,
            "on_start": "works",
            "on_stop": "works",
            "devices": {},
            "nearby": {},
            "vanished": [],
            "environments": {},
        }))
        for name in PROGRAMS:
            # -IS skips Python's site setup, most of a stand-in's run time.
            self._install(name, f"#!{sys.executable} -IS\n{STAND_INS.read_text()}")
        self.install_kde_connect()
        self.now = 1000.0
        self.failures = []
        self.game_mode()
        self.backend = self.new_backend()
        self.play()  # the frontend has loaded, and no game runs

    def _install(self, name, text):
        program = self.bin / name
        program.write_text(text)
        program.chmod(0o755)

    def new_backend(self):
        """A backend as after a Decky restart: same settings, same Deck."""
        return Backend(
            str(self.settings),
            runtime_dir=str(self.runtime),
            home=str(self.home),
            path=str(self.bin),
            on_start_failed=self.failures.append,
            clock=lambda: self.now,
        )

    # What happens on the Deck.

    def read(self, key):
        return json.loads(self._file.read_text())[key]

    def set(self, **changes):
        deck = json.loads(self._file.read_text())
        deck.update(changes)
        self._file.write_text(json.dumps(deck))

    def install_kde_connect(self):
        self._install("kdeconnectd", "#!/bin/sh\n")

    def uninstall(self, name):
        (self.bin / name).unlink()

    def game_mode(self, display=":0"):
        (self.runtime / "gamescope-environment").write_text(
            f"GAMESCOPE_WAYLAND_DISPLAY=gamescope-0\nDISPLAY={display}\n"
        )
        self.set(displays={display: "gamescope", ":1": "gamescope"})

    def desktop_mode(self):
        """Desktop Mode, with gamescope's file left behind and the display reused."""
        self.set(displays={":0": "desktop"})

    def display_refuses(self):
        """No program can open a display, for a moment or because it is gone."""
        self.set(displays={})

    def display_hangs(self):
        self._install("xprop", "#!/bin/sh\nexec /bin/sleep 30\n")

    def desktop_daemon(self):
        self.set(daemon={"unit": "desktop", "display": ":0", "command": "kdeconnectd"})

    def daemon_dies(self):
        self.set(daemon=None)

    def wait(self, seconds):
        """Let time pass, with a supervision step every five seconds."""
        for _ in range(int(seconds // 5)):
            self.now += 5
            self.backend.supervise()

    @property
    def daemon(self):
        """Who runs KDE Connect: "plugin", "other" or None."""
        daemon = self.read("daemon")
        if daemon is None:
            return None
        return "plugin" if daemon["unit"].startswith("decky-kde-connect-reloaded") else "other"

    # Shorthands for the panel.

    def state(self):
        state = self.backend.get_state()
        assert state["ok"], state
        return state

    def use(self, mode, *linked_games):
        assert self.backend.set_linked_games(list(linked_games))["ok"]
        assert self.backend.set_mode(mode)["ok"]

    def play(self, *games):
        """Steam's complete set of running games is now this."""
        assert self.backend.report_running_games([g["app_id"] for g in games])["ok"]


@pytest.fixture
def deck(tmp_path):
    return Deck(tmp_path)
