import { staticClasses } from "@decky/ui";
import { addEventListener, definePlugin, removeEventListener, toaster } from "@decky/api";
import { FaMobileAlt } from "react-icons/fa";
import { START_FAILED } from "./backend";
import { Panel, TITLE } from "./Panel";
import { watchRunningGames } from "./steam";

export default definePlugin(() => {
  const stopWatching = watchRunningGames();
  // Also with the panel closed: a failed start is the one thing worth a toast.
  const startFailed = addEventListener<[message: string]>(START_FAILED, (message) => {
    toaster.toast({ title: TITLE, body: message });
  });
  return {
    name: TITLE,
    titleView: <div className={staticClasses.Title}>{TITLE}</div>,
    content: <Panel />,
    icon: <FaMobileAlt />,
    onDismount() {
      stopWatching();
      removeEventListener(START_FAILED, startFailed);
    },
  };
});
