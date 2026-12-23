# One KDE Connect daemon on Steam's display, never restarted for a game

In Game Mode, gamescope gives Steam and games separate X displays. The original plugin followed the focused one, killing and restarting `kdeconnectd` each time focus moved, which dropped the phone. We run a single daemon on Steam's display for as long as KDE Connect should be on, and leave it to gamescope to pass its input to whatever has focus.

That gamescope does so is the claim of the Squeaks72 fork, not yet tested on our own Deck. If input doesn't reach games, go back to following the focused display.
