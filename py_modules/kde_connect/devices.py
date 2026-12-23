"""Reads and pairs Devices by asking the running daemon over D-Bus, with busctl.

KDE Connect owns all Device data: nothing is stored here. No call may make
D-Bus start a daemon that should be off, hence --auto-start=no everywhere.
"""

import json
import re

_SERVICE = "org.kde.kdeconnect"
_ROOT = "/modules/kdeconnect"
_DAEMON = f"{_SERVICE}.daemon"
_DEVICE = f"{_SERVICE}.device"
_ID = re.compile(r"[A-Za-z0-9_]+")

# Each pairing action: KDE Connect's method, which Devices it fits, and what to
# say about one it doesn't fit (the panel can be a moment behind).
ACTIONS = {
    "request": (
        "requestPairing",
        lambda d: d["reachable"]
        and not (d["paired"] or d["requested_by_us"] or d["requested_by_them"]),
        "{name} can't be paired right now",
    ),
    "accept": (
        "acceptPairing",
        lambda d: d["requested_by_them"],
        "{name} no longer asks to be paired",
    ),
    "reject": (
        "cancelPairing",
        lambda d: d["requested_by_them"],
        "{name} no longer asks to be paired",
    ),
    "cancel": (
        "cancelPairing",
        lambda d: d["requested_by_us"],
        "There is no pairing request to {name} any more",
    ),
    "unpair": (
        "unpair",
        lambda d: d["paired"],
        "{name} isn't paired",
    ),
}


class DeviceError(Exception):
    """KDE Connect refused or can't answer; the message is for the user."""


class Devices:
    def __init__(self, runner):
        self.runner = runner

    def _call(self, path, interface, method, *args):
        answer = self.runner.run(
            "busctl", "--user", "--json=short", "--auto-start=no",
            "call", _SERVICE, path, interface, method, *args,
        )
        if not answer.ok:
            raise DeviceError(answer.short_error())
        if not answer.stdout.strip():
            return None
        try:
            data = json.loads(answer.stdout)["data"]
            return data[0] if data else None
        except (ValueError, KeyError, TypeError) as exc:
            raise DeviceError(f"busctl gave an unexpected answer: {exc!r}") from exc

    def read(self, device_id):
        """One Device. Raises DeviceError when KDE Connect doesn't know it."""
        if not isinstance(device_id, str) or not _ID.fullmatch(device_id):
            raise DeviceError(f"Not a Device ID: {device_id!r}")
        properties = self._call(
            f"{_ROOT}/devices/{device_id}",
            "org.freedesktop.DBus.Properties", "GetAll", "s", _DEVICE,
        )
        try:
            values = {name: value["data"] for name, value in properties.items()}
            by_us, by_them = values["isPairRequested"], values["isPairRequestedByPeer"]
            return {
                "id": device_id,
                "name": values["name"],
                "paired": values["isPaired"],
                "reachable": values["isReachable"],
                "requested_by_us": by_us,
                "requested_by_them": by_them,
                # Outside pairing KDE Connect has a sentence here instead of a key.
                "verification_key": values.get("verificationKey") if by_us or by_them else None,
            }
        except (AttributeError, KeyError, TypeError) as exc:
            raise DeviceError(f"Device {device_id} can't be read: {exc!r}") from exc

    def list(self):
        """The Devices KDE Connect can see or is paired with, Paired devices first."""
        found = []
        for device_id in self._call(_ROOT, _DAEMON, "devices", "bb", "false", "false") or []:
            try:
                device = self.read(device_id)
            except DeviceError:
                continue  # it vanished after it was listed
            if device["paired"] or device["reachable"]:
                found.append(device)
        return sorted(found, key=lambda d: (not d["paired"], d["name"].lower(), d["id"]))

    def act(self, device_id, action):
        method, fits, refusal = ACTIONS[action]
        try:
            device = self.read(device_id)
        except DeviceError as exc:
            raise DeviceError("That Device is no longer there") from exc
        if not fits(device):
            raise DeviceError(refusal.format(name=device["name"]))
        self._call(f"{_ROOT}/devices/{device_id}", _DEVICE, method)

    def look_again(self):
        """Announce the Deck on the network again, so Devices answer."""
        self._call(_ROOT, _DAEMON, "forceOnNetworkChange")
