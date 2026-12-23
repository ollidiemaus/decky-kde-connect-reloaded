import {
  ButtonItem,
  DropdownItem,
  Field,
  PanelSection,
  PanelSectionRow,
  showModal,
} from "@decky/ui";
import { toaster } from "@decky/api";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  acceptPairing,
  cancelPairing,
  Device,
  editLinkedGames,
  Game,
  getState,
  LinkedGame,
  lookForDevices,
  Mode,
  rejectPairing,
  requestPairing,
  Result,
  setMode,
  settle,
  State,
  unpair,
} from "./backend";
import { LinkGameModal, UnpairModal } from "./modals";

export const TITLE = "KDE Connect Reloaded";

const REFRESH_MS = 2_000;

const MODES: { data: Mode; label: string }[] = [
  { data: "off", label: "Off" },
  { data: "linked_games", label: "With Linked games" },
  { data: "always_on", label: "Always on" },
];

/** Runs a change: a toast if it fails, then the panel is read again. */
type Run = (change: () => Promise<Result>) => void;

function ModeSection({ state, run }: { state: State; run: Run }) {
  return (
    <PanelSection>
      <PanelSectionRow>
        <DropdownItem
          label="Mode"
          rgOptions={MODES}
          selectedOption={state.mode}
          onChange={(option) => run(() => setMode(option.data))}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <Field
          label={state.reason}
          description={state.problem && <span style={{ color: "#ff6b6b" }}>{state.problem}</span>}
          focusable
        />
      </PanelSectionRow>
    </PanelSection>
  );
}

function LinkedGamesSection({ games, run }: { games: LinkedGame[]; run: Run }) {
  const without = (list: Game[], game: Game) =>
    list.filter((other) => other.app_id !== game.app_id);
  const link = (game: Game) =>
    run(() => editLinkedGames((linked) => [...without(linked, game), game]));
  const remove = (game: Game) => run(() => editLinkedGames((linked) => without(linked, game)));
  return (
    <PanelSection title="Linked games">
      <PanelSectionRow>
        <Field description="KDE Connect is on while at least one of these runs." focusable />
      </PanelSectionRow>
      {games.map((game) => (
        <PanelSectionRow key={game.app_id}>
          <ButtonItem
            layout="below"
            label={game.name}
            description={game.running ? "Running" : undefined}
            onClick={() => remove(game)}
          >
            Remove
          </ButtonItem>
        </PanelSectionRow>
      ))}
      <PanelSectionRow>
        <ButtonItem
          layout="below"
          onClick={() => showModal(<LinkGameModal linked={games} onPick={link} />)}
        >
          Link a game
        </ButtonItem>
      </PanelSectionRow>
    </PanelSection>
  );
}

function deviceStatus(device: Device): string {
  const key = device.verification_key ? ` Key: ${device.verification_key}` : "";
  if (device.requested_by_them) return `Wants to pair.${key}`;
  if (device.requested_by_us) return `Accept the request on the Device.${key}`;
  return `${device.paired ? "Paired" : "Not paired"}, ${
    device.reachable ? "reachable" : "not reachable"
  }`;
}

function DeviceRows({ device, run }: { device: Device; run: Run }) {
  let actions: [string, () => void][];
  if (device.requested_by_them) {
    actions = [
      ["Accept", () => run(() => acceptPairing(device.id))],
      ["Reject", () => run(() => rejectPairing(device.id))],
    ];
  } else if (device.requested_by_us) {
    actions = [["Cancel request", () => run(() => cancelPairing(device.id))]];
  } else if (device.paired) {
    const confirm = () =>
      showModal(<UnpairModal device={device} onUnpair={() => run(() => unpair(device.id))} />);
    actions = [["Unpair", confirm]];
  } else {
    actions = [["Pair", () => run(() => requestPairing(device.id))]];
  }
  return (
    <>
      {actions.map(([label, act], index) => (
        <PanelSectionRow key={label}>
          <ButtonItem
            layout="below"
            label={index === 0 ? device.name : undefined}
            description={index === 0 ? deviceStatus(device) : undefined}
            onClick={act}
          >
            {label}
          </ButtonItem>
        </PanelSectionRow>
      ))}
    </>
  );
}

function DevicesSection({ state, run }: { state: State; run: Run }) {
  if (!state.running) {
    return (
      <PanelSection title="Devices">
        <PanelSectionRow>
          <Field description="KDE Connect must be on to see and pair Devices." focusable />
        </PanelSectionRow>
      </PanelSection>
    );
  }
  return (
    <PanelSection title="Devices">
      {state.devices.length === 0 && (
        <PanelSectionRow>
          <Field
            label="No Devices found"
            description="Open KDE Connect on your phone, on the same network as the Deck."
            focusable
          />
        </PanelSectionRow>
      )}
      {state.devices.map((device) => (
        <DeviceRows key={device.id} device={device} run={run} />
      ))}
      <PanelSectionRow>
        <ButtonItem layout="below" onClick={() => run(lookForDevices)}>
          Look for Devices again
        </ButtonItem>
      </PanelSectionRow>
    </PanelSection>
  );
}

export function Panel() {
  const [state, setState] = useState<State | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  // Only the newest read counts: one begun before a change would show the past.
  const newest = useRef(0);

  const refresh = useCallback(async () => {
    const read = ++newest.current;
    const next = await settle(getState);
    if (read !== newest.current) return;
    if (next.ok) setState(next);
    setFailure(next.ok ? null : next.message);
  }, []);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let open = true;
    const loop = async () => {
      await refresh();
      if (open) timer = setTimeout(() => void loop(), REFRESH_MS);
    };
    void loop();
    return () => {
      open = false;
      newest.current++;
      clearTimeout(timer);
    };
  }, [refresh]);

  const run: Run = (change) => {
    void (async () => {
      const result = await settle(change);
      if (!result.ok) toaster.toast({ title: TITLE, body: result.message });
      await refresh();
    })();
  };

  if (!state) {
    return (
      <PanelSection>
        <PanelSectionRow>
          <Field label={failure ?? "Loading…"} focusable />
        </PanelSectionRow>
      </PanelSection>
    );
  }
  return (
    <>
      {failure && (
        <PanelSection>
          <PanelSectionRow>
            <Field label="Status can't be read" description={failure} focusable />
          </PanelSectionRow>
        </PanelSection>
      )}
      <ModeSection state={state} run={run} />
      {state.mode === "linked_games" && <LinkedGamesSection games={state.linked_games} run={run} />}
      <DevicesSection state={state} run={run} />
    </>
  );
}
