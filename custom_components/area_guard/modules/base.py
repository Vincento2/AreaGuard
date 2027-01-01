"""Base interface for AreaGuard monitoring modules."""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from ..data.context import AreaGuardAreaContext
from ..helpers import get_entry_settings


class MonitoringModule(ABC):
    """Base class for all AreaGuard monitoring modules."""

    module_id: str

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        context: AreaGuardAreaContext | None = None,
    ) -> None:
        """Initialize the monitoring module."""

        self.hass = hass
        self.entry = entry
        self.context = context

    @property
    def settings(self) -> Mapping[str, Any]:
        """Return the effective settings for this monitoring instance."""

        if self.context is not None:
            return self.context.data

        # Temporary compatibility for the existing ConfigEntry setup.
        # The new subentry setup always supplies an AreaGuardAreaContext.
        return get_entry_settings(self.entry)

    @property
    def scope_id(self) -> str:
        """Return the identifier of this monitoring instance."""

        if self.context is not None:
            return self.context.subentry_id

        return self.entry.entry_id

    @abstractmethod
    async def async_setup(self) -> None:
        """Set up the monitoring module."""

    @abstractmethod
    async def async_unload(self) -> bool:
        """Unload the monitoring module."""