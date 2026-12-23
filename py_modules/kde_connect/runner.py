"""The only place that starts system programs.

They run as subprocesses of Decky's bundled Python, which sets up an
environment (LD_LIBRARY_PATH and friends) that breaks the system's own
programs. This module cleans that up, points the programs at the user's own
session, finds them on a given search path, and stops one that hangs.
"""

import os
import shutil
import subprocess
from dataclasses import dataclass

# What a bundled (PyInstaller) Python and Decky add for themselves, and the
# display settings of whatever session Decky was started from.
_LEAKED_PREFIXES = ("LD_", "PYTHON", "_MEI", "_PYI")
_LEAKED = ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY")

TIMEOUT = 10


class ProgramError(Exception):
    """A program is missing or hung, so there is no answer to go by."""


@dataclass
class Output:
    code: int
    stdout: str
    stderr: str

    @property
    def ok(self):
        return self.code == 0

    def short_error(self):
        """The last line the program printed."""
        lines = [line.strip() for line in (self.stderr or self.stdout).splitlines()]
        return next((line for line in reversed(lines) if line), f"exit code {self.code}")


class Runner:
    def __init__(self, path, runtime_dir, home):
        self.path = path
        self.runtime_dir = runtime_dir
        self.home = home

    def find(self, program):
        """The program's full path, or None when it isn't installed."""
        return shutil.which(program, path=self.path)

    def _env(self):
        env = {
            key: value
            for key, value in os.environ.items()
            if key not in _LEAKED and not key.startswith(_LEAKED_PREFIXES)
        }
        env.update(
            PATH=self.path,
            HOME=self.home,
            XDG_RUNTIME_DIR=self.runtime_dir,
            DBUS_SESSION_BUS_ADDRESS=f"unix:path={self.runtime_dir}/bus",
            LC_ALL="C.UTF-8",
        )
        return env

    def run(self, program, *args, timeout=TIMEOUT):
        """Run a program to its end. A non-zero exit code is an answer, not an error."""
        executable = self.find(program)
        if executable is None:
            raise ProgramError(f"{program} isn't installed")
        try:
            done = subprocess.run(
                [executable, *args],
                env=self._env(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise ProgramError(f"{program} didn't answer within {timeout} seconds") from exc
        except OSError as exc:
            raise ProgramError(f"{program} can't be run: {exc}") from exc
        return Output(done.returncode, done.stdout, done.stderr)
