# decky-kde-connect-reloaded

A Decky Loader plugin that runs KDE Connect in Game Mode, so a phone can act as touchpad, keyboard and remote for the Deck. It continues the unmaintained safijari/Decky-KDE-Connect.

## Language

**Mode**:
The user's one choice of when KDE Connect runs in Game Mode: Off, With Linked games, or Always on. Only the user changes it; a game never does.
_Avoid_: Toggle, enabled, autostart

**Linked game**:
A game on the Deck, non-Steam shortcuts included, that KDE Connect runs alongside when the Mode is With Linked games: on while at least one is running, off otherwise.
_Avoid_: Configured game, trigger, watched game, auto-toggle

**Device**:
A phone, tablet or computer that KDE Connect on the Deck can see or is paired with. The Deck itself is never called a Device.
_Avoid_: Client, phone, host

**Paired device**:
A Device that the Deck and its owner have both accepted. It stays paired while out of reach, until one side unpairs.
_Avoid_: Connected device, remembered device, trusted device

**Reachable**:
Said of a Device that KDE Connect can talk to right now, paired or not.
_Avoid_: Online, connected, available
