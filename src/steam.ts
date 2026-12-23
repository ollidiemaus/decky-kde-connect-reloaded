// The Steam watcher: tells the backend which games run. It listens from plugin
// load, not from the panel, so it works with the Quick Access menu closed, and
// it never holds a launch. After every change it sends the complete set of
// running games instead of the change, so the backend can't drift.
import { Router } from "@decky/ui";
import { Game, reportRunningGames, settle } from "./backend";

// Steam's own list of running games can lag about 15 seconds behind a real exit.
const RUNNING_APPS_LAG_MS = 20_000;
const RESEND_MS = 5_000;

/** Steam hands app IDs around as uint32, sometimes as a signed number. */
function uint32(id: number) {
  return id >>> 0;
}

/**
 * The app ID in a game ID from the game-action start event. A shortcut's
 * 64-bit game ID has its 32-bit shortcut app ID in the upper half; a Steam
 * game's game ID is its app ID.
 */
function appIdFromGameId(gameId: string): number {
  try {
    const id = BigInt(gameId);
    return Number(id > 0xffffffffn ? id >> 32n : id);
  } catch {
    return 0;
  }
}

function runningAppIds(): number[] {
  return (Router?.RunningApps ?? []).map((app) => uint32(Number(app.appid))).filter(Boolean);
}

/** Start watching; returns the function that stops it. */
export function watchRunningGames(): () => void {
  // Games that already ran when the plugin loaded, and the ones seen starting
  // since, by the instance ID that their exit will name.
  const loadedWith = new Set(runningAppIds());
  const instances = new Map<number, number>();
  // Shortcuts may report app ID 0 in lifetime notifications, so the app ID is
  // taken from the launch (game-action start) that came just before.
  let launching = 0;
  let stopped = false;
  const timers = new Set<ReturnType<typeof setTimeout>>();

  const later = (ms: number, run: () => void) => {
    const timer = setTimeout(() => {
      timers.delete(timer);
      run();
    }, ms);
    timers.add(timer);
  };

  // One report at a time, always of the latest set; a failed one is sent again.
  let sending = false;
  let changed = false;
  const report = async () => {
    changed = true;
    if (sending) return;
    sending = true;
    while (changed && !stopped) {
      changed = false;
      const running = [...new Set([...loadedWith, ...instances.values()])];
      const result = await settle(() => reportRunningGames(running));
      if (!result.ok) {
        console.error("KDE Connect Reloaded: running games not reported:", result.message);
        later(RESEND_MS, () => void report());
        break;
      }
    }
    sending = false;
  };

  /**
   * Once Steam's list has caught up, drop every game known by now that isn't in
   * it. Games that start in the meantime are left alone, and none is added: a
   * game that has just exited may still be listed.
   */
  const recheckLater = () => {
    const suspects = [...instances.keys()];
    const suspectsAtLoad = [...loadedWith];
    later(RUNNING_APPS_LAG_MS, () => {
      const listed = new Set(runningAppIds());
      for (const instance of suspects) {
        if (!listed.has(instances.get(instance) ?? 0)) instances.delete(instance);
      }
      for (const appId of suspectsAtLoad) {
        if (!listed.has(appId)) loadedWith.delete(appId);
      }
      void report();
    });
  };

  const action = SteamClient.Apps.RegisterForGameActionStart((_actionId, gameId) => {
    launching = appIdFromGameId(gameId);
  });

  const lifetime = SteamClient.GameSessions.RegisterForAppLifetimeNotifications((n) => {
    if (n.bRunning) {
      const appId = uint32(n.unAppID) || launching;
      // Another game's launch may still be waiting for its own notification.
      if (appId === launching) launching = 0;
      if (!appId) return;
      loadedWith.delete(appId); // from now on its instance ID stands for it
      instances.set(n.nInstanceID, appId);
      void report();
      return;
    }
    const known = instances.get(n.nInstanceID);
    const appId = uint32(n.unAppID) || known || 0;
    instances.delete(n.nInstanceID);
    if (!appId) {
      recheckLater(); // an exit that can't be matched to a game
      return;
    }
    // An instance not seen starting is the one that ran at load.
    if (known === undefined) loadedWith.delete(appId);
    void report();
  });

  void report();
  // A game that exited just before the plugin loaded may still have been listed.
  if (loadedWith.size > 0) recheckLater();

  return () => {
    stopped = true;
    action.unregister();
    lifetime.unregister();
    timers.forEach(clearTimeout);
  };
}

// Steam's EAppType: Game, Application, Demo and Shortcut (non-Steam game).
const LINKABLE = new Set([1, 2, 8, 1073741824]);

/** The library, non-Steam shortcuts included, by name. */
export function libraryGames(): Game[] {
  // Missing until Steam has loaded the library, whatever its type says.
  const store: Partial<typeof window.collectionStore> | undefined = window.collectionStore;
  const apps = [
    ...(store?.allAppsCollection?.allApps ?? []),
    ...(store?.deckDesktopApps?.allApps ?? []),
  ];
  const games = new Map<number, Game>();
  for (const app of apps) {
    const appId = uint32(app.appid);
    if (appId && LINKABLE.has(app.app_type) && !games.has(appId)) {
      games.set(appId, { app_id: appId, name: app.display_name });
    }
  }
  return [...games.values()].sort((a, b) => a.name.localeCompare(b.name));
}
