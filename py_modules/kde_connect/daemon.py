"""The plugin's own KDE Connect daemon, on Steam's display (ADR 0002).

It runs as a transient unit of the user's service manager. The unit's fixed
name is what makes it the plugin's: it is found again after a Decky restart,
and it is the only daemon that is ever stopped here.
"""

import os
import re

from .runner import ProgramError

_UNIT = "decky-kde-connect-reloaded.service"
_DISPLAY = re.compile(r":\d+(\.\d+)?")
_DISPLAY_TIMEOUT = 3  # seconds; a working display answers at once


class StartError(Exception):
    """KDE Connect couldn't be started; the message is for the user."""


class DisplayRefused(ProgramError):
    """The display let nobody in: it is gone, or busy for a moment."""


class Daemon:
    def __init__(self, runner):
        self.runner = runner

    def game_mode_display(self):
        """Steam's X display, or None when the Deck isn't in Game Mode.

        gamescope's session file outlives the session, and Desktop Mode may
        reuse its display number, so the display itself is asked whether it is
        gamescope's.
        """
        path = os.path.join(self.runner.runtime_dir, "gamescope-environment")
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                published = dict(line.strip().split("=", 1) for line in f if "=" in line)
        except OSError:
            return None
        display = published.get("DISPLAY", "").strip("\"'")
        if not _DISPLAY.fullmatch(display):
            return None
        answer = self.runner.run(
            "xprop", "-display", display, "-root", "GAMESCOPE_PID", timeout=_DISPLAY_TIMEOUT
        )
        if not answer.ok:
            raise DisplayRefused(f"xprop: {answer.short_error()}")
        return display if "=" in answer.stdout else None

    def running(self):
        answer = self.runner.run("systemctl", "--user", "is-active", _UNIT)
        state = answer.stdout.strip()
        if not state:
            raise ProgramError(f"systemctl: {answer.short_error()}")
        return state in ("active", "activating", "reloading")

    def start(self, display):
        """Start the daemon, replacing one left over from a desktop session."""
        executable = self.runner.find("kdeconnectd")
        if executable is None:
            raise StartError("KDE Connect isn't installed on this system")
        answer = self.runner.run(
            "systemd-run",
            "--user",
            "--quiet",
            "--collect",
            f"--unit={_UNIT}",
            "--description=KDE Connect in Game Mode",
            # Report a daemon that can't be executed, and don't wait on a hung one.
            "--property=Type=exec",
            "--property=TimeoutStopSec=5",
            # The user's service manager may still have a desktop session's
            # Wayland settings. A Device's input only reaches gamescope through X11.
            "--property=UnsetEnvironment=WAYLAND_DISPLAY",
            f"--setenv=DISPLAY={display}",
            "--setenv=QT_QPA_PLATFORM=xcb",
            "--setenv=XDG_SESSION_TYPE=x11",
            executable,
            "--replace",
        )
        if not answer.ok:
            raise StartError(f"KDE Connect couldn't start: {answer.short_error()}")

    def stop(self):
        answer = self.runner.run("systemctl", "--user", "stop", _UNIT)
        if not answer.ok and self.running():
            raise ProgramError(f"KDE Connect couldn't be stopped: {answer.short_error()}")
