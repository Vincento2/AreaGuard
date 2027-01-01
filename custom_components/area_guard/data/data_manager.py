
"""Central data manager for AreaGuard."""

import logging
from collections.abc import Callable

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from .inventory import Inventory

_LOGGER = logging.getLogger(__name__)

InventoryListener = Callable[[Inventory], None]


class AreaGuardDataManager:
    """Manage shared Home Assistant registry data for AreaGuard."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the data manager."""
        self.hass = hass

        self._inventory: Inventory | None = None

        self._registry_unsubscribers: list[Callable[[], None]] = []
        self._inventory_listeners: dict[object, InventoryListener] = {}

        self._is_setup = False

    @property
    def inventory(self) -> Inventory:
        """Return the current inventory."""

        if self._inventory is None:
            raise RuntimeError(
                "AreaGuard data manager has not been set up"
            )

        return self._inventory

    def get_inventory(self) -> Inventory:
        """Return the current inventory."""

        return self.inventory

    async def async_setup(self) -> None:
        """Build the initial inventory and register registry listeners."""

        if self._is_setup:
            return

        inventory = Inventory.from_home_assistant(self.hass)

        unsubscribers = [
            self.hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED,
                self._async_registry_changed,
            ),
            self.hass.bus.async_listen(
                dr.EVENT_DEVICE_REGISTRY_UPDATED,
                self._async_registry_changed,
            ),
            self.hass.bus.async_listen(
                ar.EVENT_AREA_REGISTRY_UPDATED,
                self._async_registry_changed,
            ),
        ]

        self._inventory = inventory
        self._registry_unsubscribers = unsubscribers
        self._is_setup = True

        _LOGGER.debug(
            "AreaGuard data manager initialized with %s entities, "
            "%s devices and %s areas",
            len(inventory.entities),
            len(inventory.devices),
            len(inventory.areas),
        )

    async def async_unload(self) -> None:
        """Remove registry listeners and release inventory resources."""

        for unsubscribe in reversed(self._registry_unsubscribers):
            unsubscribe()

        self._registry_unsubscribers.clear()
        self._inventory_listeners.clear()

        self._inventory = None
        self._is_setup = False

    @callback
    def async_add_inventory_listener(
        self,
        listener: InventoryListener,
    ) -> Callable[[], None]:
        """Register a callback for inventory updates.

        The listener is called synchronously with the new inventory.
        It should schedule asynchronous work itself when necessary.
        """

        if not self._is_setup:
            raise RuntimeError(
                "Cannot subscribe before the data manager is set up"
            )

        listener_id = object()
        self._inventory_listeners[listener_id] = listener

        @callback
        def unsubscribe() -> None:
            """Remove this inventory listener."""

            self._inventory_listeners.pop(listener_id, None)

        return unsubscribe

    @callback
    def _async_registry_changed(self, event: Event) -> None:
        """Rebuild the inventory after a registry change."""

        if not self._is_setup:
            return

        self._inventory = Inventory.from_home_assistant(self.hass)

        inventory = self._inventory

        for listener in tuple(self._inventory_listeners.values()):
            try:
                listener(inventory)
            except Exception:
                _LOGGER.exception(
                    "AreaGuard inventory listener failed"
                )
