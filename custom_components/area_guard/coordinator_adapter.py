"""Compatibility adapter between monitoring modules and AreaGuard entities."""

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN
from .modules.battery import BatteryMonitoringModule

_LOGGER = logging.getLogger(__name__)

BatteryData = dict[str, Any]


class AreaGuardCoordinatorAdapter(
    DataUpdateCoordinator[BatteryData],
):
    """Expose monitoring module data through the existing coordinator API."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        battery_module: BatteryMonitoringModule,
        coordinator_id: str | None = None,
    ) -> None:
        """Initialize the coordinator adapter."""

        self.entry = entry
        self.battery_module = battery_module

        self.coordinator_id = coordinator_id or entry.entry_id
        self._unsub_module_listener = None

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{self.coordinator_id}",
            update_method=self._async_update_data,
            update_interval=None,
        )

    async def async_setup(self) -> None:
        """Subscribe to battery module updates and publish initial data."""

        if self._unsub_module_listener is not None:
            return

        self._unsub_module_listener = (
            self.battery_module.add_listener(
                self._async_module_data_updated
            )
        )

        try:
            # The battery module has already calculated its initial data.
            self.async_set_updated_data(
                self.battery_module.data
            )

        except Exception:
            self._unsub_module_listener()
            self._unsub_module_listener = None
            raise

    async def async_unload(self) -> None:
        """Remove the subscription to the battery monitoring module."""

        if self._unsub_module_listener is not None:
            self._unsub_module_listener()
            self._unsub_module_listener = None

    async def _async_update_data(self) -> BatteryData:
        """Return the latest data from the battery monitoring module."""

        return self.battery_module.data

    @callback
    def _async_module_data_updated(
        self,
        data: BatteryData,
    ) -> None:
        """Forward module updates to existing coordinator listeners."""

        if self._unsub_module_listener is None:
            return

        self.async_set_updated_data(data)


async def async_setup_area_guard_coordinator_adapter(
    hass: HomeAssistant,
    entry: ConfigEntry,
    battery_module: BatteryMonitoringModule,
    coordinator_id: str | None = None,
) -> AreaGuardCoordinatorAdapter:
    """Create and initialize the coordinator adapter."""

    coordinator = AreaGuardCoordinatorAdapter(
        hass,
        entry,
        battery_module,
        coordinator_id=coordinator_id,
    )

    await coordinator.async_setup()

    return coordinator