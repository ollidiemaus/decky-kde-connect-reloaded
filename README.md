# KDE Connect Reloaded

A [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) plugin that runs KDE Connect in Game Mode on the Steam Deck, so a phone can act as touchpad, keyboard and remote.

It continues [Decky-KDE-Connect](https://github.com/safijari/Decky-KDE-Connect) by Jariullah Safi, which is unmaintained and no longer starts on current SteamOS. The code is new; the idea is his.

## What it does

Pick a **Mode** in the Quick Access menu. It is remembered across reboots, and only you change it:

- **Off**: KDE Connect doesn't run in Game Mode. A fresh install starts here.
- **With Linked games**: it runs while at least one **Linked game** is running, and stops when the last one exits. Link any game from your library, non-Steam shortcuts included.
- **Always on**: it runs whenever the Deck is in Game Mode.

The panel says whether KDE Connect is on and why, and what is wrong if it can't start. You also get a toast then; otherwise the plugin stays quiet.

Under **Devices** you see the phones, tablets and computers KDE Connect knows, and can pair or unpair them without leaving Game Mode. While pairing, compare the key shown with the one on the Device. KDE Connect must be on for this.

## Good to know

- Pairings are shared with Desktop Mode, so you pair a Device only once. Desktop Mode's own KDE Connect is left alone, whatever the Mode is.
- A Linked game has exited when everything Steam started for it has ended. With a launcher that stays open, like Battle.net in front of WoW, KDE Connect stays on until the launcher closes.
- The original plugin can be installed at the same time, but don't switch both on: the original stops every KDE Connect on the Deck, this plugin's included.
- Only current stable SteamOS is supported. Other systems with a gamescope session may work if they have `kdeconnectd`, `systemd` and `xprop`.

## Install and updates

Releases are on [GitHub](https://github.com/ollidiemaus/decky-kde-connect-reloaded/releases). Install `decky-kde-connect-reloaded.zip` from Decky's developer settings; [deckyup](https://github.com/nukeador/deckyup) then offers updates.

## Development

```bash
pnpm install
pnpm run build        # frontend -> dist/index.js
pnpm run typecheck
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest -n 4 # backend tests, against stand-ins for the SteamOS programs
```

The backend lives in `py_modules/kde_connect/` (`runner.py` starts system programs, `store.py` keeps the settings, `daemon.py` runs KDE Connect, `devices.py` talks to it, `service.py` decides when it runs) and `main.py` exposes it to the frontend. Vocabulary follows [GLOSSARY.md](GLOSSARY.md), decisions are in [docs/adr/](docs/adr/).

To release, push a `vX.Y.Z` tag:

```bash
git tag v0.2.0 && git push origin v0.2.0
```

The release workflow tests and builds the plugin, writes the tag's version into the zip's `package.json`, and publishes `decky-kde-connect-reloaded.zip`. Put anything the notes should say first in `docs/releases/vX.Y.Z.md`. Publishing a release with a new tag from GitHub's web interface works too: the workflow attaches the zip about a minute later, and keeps the notes you typed.

## License

BSD-3-Clause, see [LICENSE](LICENSE). Based on the [Decky plugin template](https://github.com/SteamDeckHomebrew/decky-plugin-template), after the original by [Jariullah Safi](https://github.com/safijari).
