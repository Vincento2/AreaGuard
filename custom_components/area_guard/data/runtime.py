
"""Runtime lifecycle management for AreaGuard."""

import asyncio

from homeassistant.core import HomeAssistant

from .data_manager import AreaGuardDataManager


class AreaGuardRuntime:
    """Manage shared AreaGuard resources across config entries."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the AreaGuard runtime."""
        self.hass = hass
        self._data_manager: AreaGuardDataManager | None = None
        self._entry_ids: set[str] = set()
        self._lock = asyncio.Lock()

    @property
    def data_manager(self) -> AreaGuardDataManager | None:
        """Return the shared data manager, if initialized."""
        return self._data_manager

    @property
    def active_entry_ids(self) -> frozenset[str]:
        """Return the IDs of entries using the runtime."""
        return frozenset(self._entry_ids)

    async def async_add_entry(
        self,
        entry_id: str,
    ) -> AreaGuardDataManager:
        """Acquire shared resources for a config entry."""
        async with self._lock:
            if entry_id in self._entry_ids:
                if self._data_manager is None:
                    raise RuntimeError(
                        "AreaGuard runtime has an invalid entry state"
                    )
                return self._data_manager

            if self._data_manager is None:
                data_manager = AreaGuardDataManager(self.hass)
                await data_manager.async_setup()
                self._data_manager = data_manager

            self._entry_ids.add(entry_id)

            return self._data_manager

    async def async_remove_entry(self, entry_id: str) -> None:
        """Release shared resources for a config entry."""
        async with self._lock:
            if entry_id not in self._entry_ids:
                return

            self._entry_ids.remove(entry_id)

            if self._entry_ids or self._data_manager is None:
                return

            data_manager = self._data_manager

            try:
                await data_manager.async_unload()
            except Exception:
                # Keep the runtime recoverable if cleanup fails.
                self._entry_ids.add(entry_id)
                raise

            self._data_manager = None
