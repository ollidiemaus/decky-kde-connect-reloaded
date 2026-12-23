"""Stand-ins for the SteamOS programs the backend runs.

conftest.py installs this file under each program's name in a folder that is
the backend's whole command search path. They share one JSON file, the state of
a pretend Deck: which X displays there are, which KDE Connect daemon runs, and
the Devices it knows.
"""

import json
import os
import sys

BIN = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(os.path.dirname(BIN), "deck.json")
KDE_CONNECT = "org.kde.kdeconnect"


def fail(message, code=1):
    print(message, file=sys.stderr)
    sys.exit(code)


def xprop(deck, args):
    assert args[0] == "-display" and args[2:] == ["-root", "GAMESCOPE_PID"], args
    owner = deck["displays"].get(args[1])
    if owner is None:
        fail(f"xprop:  unable to open display '{args[1]}'")
    if owner == "gamescope":
        print("GAMESCOPE_PID(CARDINAL) = 1234")
    else:
        print("GAMESCOPE_PID:  no such atom on any window.")


def systemd_run(deck, args):
    options, command = [], []
    for i, arg in enumerate(args):
        if not arg.startswith("-"):
            command = args[i:]
            break
        options.append(arg)
    assert "--user" in options, args
    unit = next(o.split("=", 1)[1] for o in options if o.startswith("--unit="))
    env = dict(o.split("=", 2)[1:] for o in options if o.startswith("--setenv="))
    running = deck["daemon"]
    if running and running["unit"] == unit:
        fail(f"Failed to start transient service unit: Unit {unit} was already loaded")
    deck["starts"] += 1
    if deck["on_start"] == "fails":
        fail("Failed to start transient service unit: out of luck")
    if deck["on_start"] == "dies":
        return
    if running and "--replace" not in command:
        return  # KDE Connect lets the daemon that is already there live, and exits
    deck["daemon"] = {"unit": unit, "display": env.get("DISPLAY"), "command": command[0]}


def systemctl(deck, args):
    assert args[0] == "--user", args
    daemon, unit = deck["daemon"], args[-1]
    ours = bool(daemon) and daemon["unit"] == unit
    if args[1] == "is-active":
        print("active" if ours else "inactive")
        sys.exit(0 if ours else 3)
    if args[1] == "stop":
        if ours and deck["on_stop"] == "fails":
            fail("Failed to stop unit: out of luck")
        if ours:
            deck["daemon"] = None
        return
    raise AssertionError(args)


def busctl(deck, args):
    options = [a for a in args if a.startswith("--")]
    call, dest, path, interface, method, *params = [a for a in args if not a.startswith("--")]
    assert "--user" in options and call == "call" and dest == KDE_CONNECT, args
    if not deck["daemon"]:
        if "--auto-start=no" in options:
            fail("Call failed: The name org.kde.kdeconnect was not provided by any .service files")
        deck["daemon"] = {"unit": "dbus-activated", "display": None, "command": "kdeconnectd"}

    def reply(kind, value):
        print(json.dumps({"type": kind, "data": [value]}))

    root = "/modules/kdeconnect"
    devices = deck["devices"]
    if path == root:
        assert interface == f"{KDE_CONNECT}.daemon", args
        if method == "devices":
            assert params == ["bb", "false", "false"], args
            return reply("as", list(devices) + deck["vanished"])
        if method == "forceOnNetworkChange":
            devices.update(deck["nearby"])
            return None
        raise AssertionError(args)

    device = devices.get(path.removeprefix(f"{root}/devices/"))
    if device is None:
        fail(f"Call failed: Unknown object '{path}'.")
    if interface == "org.freedesktop.DBus.Properties":
        assert [method, *params] == ["GetAll", "s", f"{KDE_CONNECT}.device"], args
        pairing = device["pairing"]
        in_progress = pairing in ("requested", "requested_by_peer")
        key = device["key"] if in_progress else "Pairing is not in progress"
        return reply("a{sv}", {
            "name": {"type": "s", "data": device["name"]},
            "isReachable": {"type": "b", "data": device["reachable"]},
            "isPaired": {"type": "b", "data": pairing == "paired"},
            "isPairRequested": {"type": "b", "data": pairing == "requested"},
            "isPairRequestedByPeer": {"type": "b", "data": pairing == "requested_by_peer"},
            "verificationKey": {"type": "s", "data": key},
        })
    assert interface == f"{KDE_CONNECT}.device" and not params, args
    device["pairing"] = {
        "requestPairing": "requested",
        "acceptPairing": "paired",
        "cancelPairing": "none",
        "unpair": "none",
    }[method]
    return None


def main():
    name = os.path.basename(sys.argv[0])
    with open(STATE, encoding="utf-8") as f:
        deck = json.load(f)
    deck["environments"][name] = dict(os.environ)
    program = {
        "xprop": xprop,
        "systemd-run": systemd_run,
        "systemctl": systemctl,
        "busctl": busctl,
    }[name]
    try:
        program(deck, sys.argv[1:])
    finally:
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(deck, f)


if __name__ == "__main__":
    main()
