import {
  ConfirmModal,
  DialogBody,
  DialogButton,
  DialogHeader,
  Field,
  ModalRoot,
  TextField,
} from "@decky/ui";
import { useMemo, useState } from "react";
import { Device, Game } from "./backend";
import { libraryGames } from "./steam";

interface ModalProps {
  closeModal?: () => void;
}

/** Pick a game from the library, leaving out the ones already linked. */
export function LinkGameModal({
  linked,
  onPick,
  closeModal,
}: ModalProps & { linked: Game[]; onPick: (game: Game) => void }) {
  const [filter, setFilter] = useState("");
  const games = useMemo(() => {
    const appIds = new Set(linked.map((game) => game.app_id));
    return libraryGames().filter((game) => !appIds.has(game.app_id));
  }, [linked]);
  const shown = games.filter((game) => game.name.toLowerCase().includes(filter.toLowerCase()));
  return (
    <ModalRoot closeModal={closeModal} bAllowFullSize>
      <DialogHeader>Link a game</DialogHeader>
      <DialogBody>
        <TextField label="Filter" value={filter} onChange={(e) => setFilter(e.target.value)} />
        {shown.length === 0 && <Field label="No games found" focusable />}
        {shown.map((game) => (
          <DialogButton
            key={game.app_id}
            style={{ marginTop: 4 }}
            onClick={() => {
              onPick(game);
              closeModal?.();
            }}
          >
            {game.name}
          </DialogButton>
        ))}
      </DialogBody>
    </ModalRoot>
  );
}

export function UnpairModal({
  device,
  onUnpair,
  closeModal,
}: ModalProps & { device: Device; onUnpair: () => void }) {
  return (
    <ConfirmModal
      strTitle={`Unpair ${device.name}?`}
      strDescription="It can no longer control the Deck, in Desktop Mode either, until you pair it again."
      strOKButtonText="Unpair"
      bDestructiveWarning
      closeModal={closeModal}
      onOK={onUnpair}
    />
  );
}
