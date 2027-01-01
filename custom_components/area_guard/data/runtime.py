"""Runtime lifecycle management for AreaGuard."""

import asyncio
import logging
from typing import Any

from homeassistant.core import HomeAssistant

from .context import AreaGuardAreaContext
from .data_manager import AreaGuardDataManager

_LOGGER = logging.getLogger(__name__)


class AreaGuardRuntime:
    """Manage shared resources across AreaGuard monitoring subentries."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the AreaGuard runtime."""

        self.hass = hass

        self._data_manager: AreaGuardDataManager | None = None
        self._entry_ids: set[str] = set()
        self._lock = asyncio.Lock()

        # Area-specific runtime resources.
        self.area_contexts: dict[str, AreaGuardAreaContext] = {}
        self.module_managers: dict[str, Any] = {}
        self.coordinators: dict[str, Any] = {}

    @property
    def data_manager(self) -> AreaGuardDataManager | None:
        """Return the shared data manager, if initialized."""

        return self._data_manager

    @property
    def active_entry_ids(self) -> frozenset[str]:
        """Return the IDs of subentries using the runtime."""

        return frozenset(self._entry_ids)

    async def async_add_entry(
        self,
        entry_id: str,
    ) -> AreaGuardDataManager:
        """Acquire shared resources for an area subentry."""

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

    async def async_remove_entry(
        self,
        entry_id: str,
    ) -> None:
        """Release shared resources for an area subentry."""

        async with self._lock:
            if entry_id not in self._entry_ids:
                return

            if (
                entry_id in self.module_managers
                or entry_id in self.coordinators
            ):
                raise RuntimeError(
                    f"AreaGuard resources for subentry "
                    f"'{entry_id}' have not been released"
                )

            self._entry_ids.remove(entry_id)
            self.area_contexts.pop(entry_id, None)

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

    async def async_unload(self) -> bool:
        """Release all shared resources when no areas remain."""

        if self.module_managers or self.coordinators:
            _LOGGER.error(
                "Cannot unload AreaGuard runtime while area-specific "
                "resources are still registered"
            )

            return False

        unload_success = True

        for entry_id in tuple(self._entry_ids):
            try:
                await self.async_remove_entry(entry_id)

            except Exception:
                unload_success = False

                _LOGGER.exception(
                    "Failed to release AreaGuard runtime for subentry %s",
                    entry_id,
                )

        return unload_success