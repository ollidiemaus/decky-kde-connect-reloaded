// The backend API contract (see main.py and py_modules/kde_connect/service.py).
import { callable } from "@decky/api";

export interface Result {
  ok: boolean;
  message: string;
  error?: string | null;
}

export type Mode = "off" | "linked_games" | "always_on";

/** A game as it is linked: Steam app ID (a shortcut's 32-bit app ID) and its name then. */
export interface Game {
  app_id: number;
  name: string;
}

export interface LinkedGame extends Game {
  running: boolean;
}

export interface Device {
  id: string;
  name: string;
  paired: boolean;
  reachable: boolean;
  requested_by_us: boolean;
  requested_by_them: boolean;
  /** Only while a pairing request is open, to compare with the one on the Device. */
  verification_key: string | null;
}

export interface State extends Result {
  mode: Mode;
  running: boolean;
  /** Why KDE Connect is on or off, such as "Off: no Linked game is running". */
  reason: string;
  /** What is wrong right now, if anything. */
  error: string | null;
  linked_games: LinkedGame[];
  devices: Device[];
}

export const getState = callable<[], State>("get_state");
export const setMode = callable<[mode: Mode], Result>("set_mode");
export const setLinkedGames = callable<[games: Game[]], Result>("set_linked_games");
export const reportRunningGames = callable<[appIds: number[]], Result>("report_running_games");
export const requestPairing = callable<[deviceId: string], Result>("request_pairing");
export const acceptPairing = callable<[deviceId: string], Result>("accept_pairing");
export const rejectPairing = callable<[deviceId: string], Result>("reject_pairing");
export const cancelPairing = callable<[deviceId: string], Result>("cancel_pairing");
export const unpair = callable<[deviceId: string], Result>("unpair");
export const lookForDevices = callable<[], Result>("look_for_devices");

/** The backend announces a failed start under this name, once per run of failures. */
export const START_FAILED = "start_failed";

/** A callable's result, or a failure result if the call itself threw. */
export async function settle<R extends Result>(call: () => Promise<R>): Promise<R> {
  try {
    return await call();
  } catch (e) {
    return { ok: false, error: "internal", message: `Unexpected error: ${e}` } as R;
  }
}
