"""Keeps the Mode and the Linked games as JSON in the plugin's settings directory."""

import json
import os
import tempfile

OFF = "off"
LINKED_GAMES = "linked_games"
ALWAYS_ON = "always_on"
MODES = (OFF, LINKED_GAMES, ALWAYS_ON)

_FILE = "settings.json"


def clean_games(games):
    """[{app_id, name}], the first of each app ID. Raises ValueError for anything else."""
    if not isinstance(games, list):
        raise ValueError(f"Not a list of games: {games!r}")
    cleaned = {}
    for game in games:
        app_id = game.get("app_id") if isinstance(game, dict) else None
        if not is_app_id(app_id):
            raise ValueError(f"Not a game: {game!r}")
        cleaned.setdefault(app_id, {"app_id": app_id, "name": str(game.get("name") or app_id)})
    return list(cleaned.values())


def is_app_id(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


class SettingsStore:
    def __init__(self, settings_dir, logger):
        self.settings_dir = settings_dir
        self.path = os.path.join(settings_dir, _FILE)
        self.logger = logger

    def load(self):
        """(Mode, Linked games). Missing or unreadable settings mean Off without any."""
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            mode, games = data["mode"], clean_games(data["linked_games"])
            if mode not in MODES:
                raise ValueError(f"Not a Mode: {mode!r}")
            return mode, games
        except FileNotFoundError:
            return OFF, []
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.logger.warning("Settings can't be read, starting with Off: %r", exc)
            return OFF, []

    def save(self, mode, linked_games):
        os.makedirs(self.settings_dir, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".settings-", suffix=".json", dir=self.settings_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"mode": mode, "linked_games": linked_games}, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except FileNotFoundError:
                pass
            raise
