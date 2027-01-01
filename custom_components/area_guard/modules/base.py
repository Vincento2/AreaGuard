
"""Base interface for AreaGuard monitoring modules."""

from abc import ABC, abstractmethod

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant


class MonitoringModule(ABC):
    """Base class for all AreaGuard monitoring modules."""

    module_id: str

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the monitoring module."""
        self.hass = hass
        self.entry = entry

    @abstractmethod
    async def async_setup(self) -> None:
        """Set up the monitoring module."""

    @abstractmethod
    async def async_unload(self) -> bool:
        """Unload the monitoring module."""
