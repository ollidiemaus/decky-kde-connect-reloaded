"""Decky entry point: exposes the backend to the frontend and supervises it.

Every call runs in a thread, so a slow system program never blocks Decky's
event loop. The backend itself makes sure that changes don't overlap.
"""

import asyncio
import os
import sys

import decky

_PY_MODULES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "py_modules")
if _PY_MODULES not in sys.path:
    sys.path.insert(0, _PY_MODULES)

from kde_connect import Backend  # noqa: E402

_SUPERVISION_SECONDS = 5
_SYSTEM_PATH = ["/usr/local/bin", "/usr/bin", "/bin"]


def _search_path():
    inherited = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    return os.pathsep.join(dict.fromkeys(inherited + _SYSTEM_PATH))


class Plugin:
    _backend = None
    _supervision = None

    async def _call(self, name, *args):
        try:
            return await asyncio.to_thread(getattr(self._backend, name), *args)
        except Exception as exc:  # never let the panel see a raw exception
            decky.logger.exception("%s failed", name)
            return {"ok": False, "error": "internal", "message": f"Unexpected error: {exc}"}

    async def get_state(self):
        return await self._call("get_state")

    async def set_mode(self, mode: str):
        return await self._call("set_mode", mode)

    async def set_linked_games(self, games: list):
        return await self._call("set_linked_games", games)

    async def report_running_games(self, app_ids: list):
        return await self._call("report_running_games", app_ids)

    async def request_pairing(self, device_id: str):
        return await self._call("request_pairing", device_id)

    async def accept_pairing(self, device_id: str):
        return await self._call("accept_pairing", device_id)

    async def reject_pairing(self, device_id: str):
        return await self._call("reject_pairing", device_id)

    async def cancel_pairing(self, device_id: str):
        return await self._call("cancel_pairing", device_id)

    async def unpair(self, device_id: str):
        return await self._call("unpair", device_id)

    async def look_for_devices(self):
        return await self._call("look_for_devices")

    async def _supervise(self):
        while True:
            await self._call("supervise")
            await asyncio.sleep(_SUPERVISION_SECONDS)

    async def _main(self):
        loop = asyncio.get_running_loop()

        def start_failed(message):  # called from a worker thread
            asyncio.run_coroutine_threadsafe(decky.emit("start_failed", message), loop)

        self._backend = Backend(
            decky.DECKY_PLUGIN_SETTINGS_DIR,
            runtime_dir=f"/run/user/{os.getuid()}",
            home=decky.DECKY_USER_HOME,
            path=_search_path(),
            on_start_failed=start_failed,
            logger=decky.logger,
        )
        self._supervision = loop.create_task(self._supervise())
        decky.logger.info("KDE Connect Reloaded loaded")

    async def _unload(self):
        if self._supervision:
            self._supervision.cancel()
        if self._backend:
            await self._call("shut_down")
        decky.logger.info("KDE Connect Reloaded unloaded")

    async def _uninstall(self):
        pass
