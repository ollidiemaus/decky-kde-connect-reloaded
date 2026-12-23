"""Everything the plugin does, behind one object. main.py exposes it to the frontend.

One rule decides whether KDE Connect should run (_wanted). Every change and
every supervision step re-applies it; applying it twice does nothing extra.
"""

import logging
import threading
import time

from .daemon import Daemon, StartError
from .devices import DeviceError, Devices
from .runner import ProgramError, Runner
from .store import ALWAYS_ON, LINKED_GAMES, MODES, OFF, SettingsStore, clean_games, is_app_id


_COULDNT_START = "couldn't start"
_COULDNT_STOP = "couldn't be stopped"

# A daemon that ends within this many seconds of its start counts as a failed start.
_SETTLED = 30
# Seconds to wait before trying a failed start again; the last one repeats.
_RETRY_WAITS = (5, 10, 20, 40, 60)


class Backend:
    def __init__(
        self,
        settings_dir,
        *,
        runtime_dir,
        home,
        path,
        on_start_failed=lambda message: None,
        clock=time.monotonic,
        logger=None,
    ):
        self._log = logger or logging.getLogger("kde_connect")
        self._store = SettingsStore(settings_dir, self._log)
        runner = Runner(path, runtime_dir, home)
        self._daemon = Daemon(runner)
        self._devices = Devices(runner)
        self._on_start_failed = on_start_failed
        self._clock = clock
        # Changes are serialised, so two of them can't start two daemons.
        self._lock = threading.Lock()
        self._mode, self._linked_games = self._store.load()
        self._running_games = frozenset()  # never stored: the frontend reports them
        self._shut_down = False
        self._error = None  # what the panel shows until it is resolved
        self._started_at = None  # when this backend last started the daemon
        self._failed_starts = 0  # in the current run of failures
        self._retry_at = 0

    # The panel's view.

    def get_state(self):
        error = self._error
        display, running, devices = None, False, []
        try:
            running = self._daemon.running()
            if self._mode != OFF:
                display = self._daemon.game_mode_display()
            if running:
                devices = self._devices.list()
        except ProgramError as exc:
            error = error or str(exc)
        except DeviceError as exc:
            # A daemon that has just started isn't on D-Bus yet.
            self._log.info("Devices can't be read: %s", exc)
        return _ok(
            mode=self._mode,
            running=running,
            reason=self._reason(running, display, error),
            error=error,
            linked_games=[
                {**game, "running": game["app_id"] in self._running_games}
                for game in self._linked_games
            ],
            devices=devices,
        )

    def _reason(self, running, display, error):
        games = self._running_linked_games()
        if running:
            if self._mode == ALWAYS_ON:
                return "On: the Mode is Always on"
            if self._mode == LINKED_GAMES and games:
                return f"On: {', '.join(games)} {'is' if len(games) == 1 else 'are'} running"
            return f"On: KDE Connect {_COULDNT_STOP if error else 'is about to stop'}"
        if self._mode == OFF:
            return "Off: the Mode is Off"
        if display is None:
            if error:
                return "Off: can't tell whether the Deck is in Game Mode"
            return "Off: the Deck isn't in Game Mode"
        if self._mode == LINKED_GAMES and not self._linked_games:
            return "Off: no game is linked yet"
        if self._mode == LINKED_GAMES and not games:
            return "Off: no Linked game is running"
        return f"Off: KDE Connect {_COULDNT_START if error else 'is about to start'}"

    # Changes.

    def set_mode(self, mode):
        if mode not in MODES:
            return _fail("bad_mode", f"Not a Mode: {mode!r}")
        with self._lock:
            try:
                self._store.save(mode, self._linked_games)
            except OSError as exc:
                return self._not_saved("The Mode", exc)
            self._mode = mode
            self._log.info("Mode: %s", mode)
            self._apply()
        return _ok()

    def set_linked_games(self, games):
        """Replace the Linked games: [{app_id, name}]."""
        try:
            games = clean_games(games)
        except ValueError as exc:
            return _fail("bad_game", str(exc))
        with self._lock:
            try:
                self._store.save(self._mode, games)
            except OSError as exc:
                return self._not_saved("The Linked games", exc)
            self._linked_games = games
            self._apply()
        return _ok()

    def report_running_games(self, app_ids):
        """Take over the complete set of games Steam runs right now."""
        if not isinstance(app_ids, list) or not all(is_app_id(app_id) for app_id in app_ids):
            return _fail("bad_game", f"Not a list of app IDs: {app_ids!r}")
        with self._lock:
            self._running_games = frozenset(app_ids)
            self._apply()
        return _ok()

    # Devices.

    def request_pairing(self, device_id):
        return self._with_devices(lambda: self._devices.act(device_id, "request"))

    def accept_pairing(self, device_id):
        return self._with_devices(lambda: self._devices.act(device_id, "accept"))

    def reject_pairing(self, device_id):
        return self._with_devices(lambda: self._devices.act(device_id, "reject"))

    def cancel_pairing(self, device_id):
        return self._with_devices(lambda: self._devices.act(device_id, "cancel"))

    def unpair(self, device_id):
        return self._with_devices(lambda: self._devices.act(device_id, "unpair"))

    def look_for_devices(self):
        return self._with_devices(self._devices.look_again)

    def _with_devices(self, action):
        """Run an action on the plugin's own daemon, never on Desktop Mode's."""
        try:
            if not self._daemon.running():
                return _fail("not_running", "KDE Connect must be on for this")
            action()
        except (DeviceError, ProgramError) as exc:
            return _fail("device", str(exc))
        return _ok()

    # The plugin's life.

    def supervise(self):
        """One supervision step, called every few seconds while the plugin is loaded."""
        with self._lock:
            self._apply()
        return _ok()

    def shut_down(self):
        """Stop KDE Connect for good: the plugin is being unloaded."""
        with self._lock:
            self._shut_down = True
            self._apply()
        return _ok()

    def _not_saved(self, what, exc):
        self._log.error("Settings can't be saved: %s", exc)
        return _fail("not_saved", f"{what} couldn't be saved: {exc.strerror or exc}")

    # The rule.

    def _running_linked_games(self):
        return [g["name"] for g in self._linked_games if g["app_id"] in self._running_games]

    def _wanted(self, display):
        if self._shut_down or display is None:
            return False
        if self._mode == LINKED_GAMES:
            return bool(self._running_linked_games())
        return self._mode == ALWAYS_ON

    def _apply(self):
        """Make the daemon match the rule. Called with the lock held."""
        try:
            self._start_or_stop()
        except ProgramError as exc:
            # No answer is no reason to change anything: say so and try again.
            if self._error != str(exc):
                self._log.error("%s", exc)
            self._error = str(exc)

    def _start_or_stop(self):
        try:
            display = self._daemon.game_mode_display()
        except ProgramError:
            # Off is Off wherever the Deck is; the other Modes need to know.
            if self._mode != OFF and not self._shut_down:
                raise
            display = None
        else:
            if display is None:
                self._running_games = frozenset()  # Steam's games ended with Game Mode
        running = self._daemon.running()
        if not self._wanted(display):
            if running:
                self._daemon.stop()
                self._log.info("KDE Connect stopped")
            self._started_at = None
            self._end_run_of_failures()
        elif running:
            self._error = None
            if self._started_at is None or self._clock() - self._started_at >= _SETTLED:
                self._end_run_of_failures()
        else:
            self._start(display)

    def _start(self, display):
        """Start the daemon, unless a failed start is to be waited out first."""
        now = self._clock()
        started_at, self._started_at = self._started_at, None
        if started_at is not None:
            if now - started_at < _SETTLED:
                self._start_failed("KDE Connect stopped right after it started")
                return
            self._log.warning("KDE Connect ended by itself, restarting it")
            self._end_run_of_failures()
        if now < self._retry_at:
            return
        try:
            self._daemon.start(display)
        except (StartError, ProgramError) as exc:
            self._start_failed(str(exc))
            return
        self._started_at = now
        self._log.info("KDE Connect started on display %s", display)
        if self._daemon.running():  # it may have died again already
            self._error = None

    def _start_failed(self, message):
        """Schedule the next attempt, and announce the first of a run of failures."""
        wait = _RETRY_WAITS[min(self._failed_starts, len(_RETRY_WAITS) - 1)]
        self._failed_starts += 1
        self._retry_at = self._clock() + wait
        self._error = message
        self._log.error("%s (attempt %d, next in %d s)", message, self._failed_starts, wait)
        if self._failed_starts == 1:
            self._on_start_failed(message)

    def _end_run_of_failures(self):
        self._error = None
        self._failed_starts = 0
        self._retry_at = 0


def _ok(message="", **values):
    return {"ok": True, "message": message, **values}


def _fail(error, message):
    return {"ok": False, "error": error, "message": message}
