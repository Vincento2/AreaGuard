
"""Central data manager for AreaGuard."""

import logging
from collections.abc import Callable, Iterable
from datetime import datetime

from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.event import async_call_later

from .inventory import Inventory
from .subscriptions import StateSubscriptionManager

_LOGGER = logging.getLogger(__name__)

REGISTRY_REFRESH_DELAY = 0.1

InventoryListener = Callable[[Inventory], None]
StateChangeListener = Callable[[Event], None]


class AreaGuardDataManager:
    """Manage shared Home Assistant data for AreaGuard."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the data manager."""
        self.hass = hass

        self._inventory: Inventory | None = None

        self._registry_unsubscribers: list[Callable[[], None]] = []
        self._inventory_listeners: dict[object, InventoryListener] = {}

        self._subscriptions = StateSubscriptionManager(hass)

        self._pending_refresh_unsubscribe: Callable[[], None] | None = None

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

    @callback
    def get_state(self, entity_id: str) -> State | None:
        """Return the current Home Assistant state of an entity."""

        return self.hass.states.get(entity_id)

    async def async_setup(self) -> None:
        """Initialize inventory, subscriptions and registry listeners."""

        if self._is_setup:
            return

        await self._subscriptions.async_setup()

        unsubscribers: list[Callable[[], None]] = []

        try:
            inventory = Inventory.from_home_assistant(self.hass)

            unsubscribers.append(
                self.hass.bus.async_listen(
                    er.EVENT_ENTITY_REGISTRY_UPDATED,
                    self._async_registry_changed,
                )
            )

            unsubscribers.append(
                self.hass.bus.async_listen(
                    dr.EVENT_DEVICE_REGISTRY_UPDATED,
                    self._async_registry_changed,
                )
            )

            unsubscribers.append(
                self.hass.bus.async_listen(
                    ar.EVENT_AREA_REGISTRY_UPDATED,
                    self._async_registry_changed,
                )
            )

        except Exception:
            for unsubscribe in reversed(unsubscribers):
                unsubscribe()

            await self._subscriptions.async_unload()
            raise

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
        """Remove listeners and release shared resources."""

        if self._pending_refresh_unsubscribe is not None:
            self._pending_refresh_unsubscribe()
            self._pending_refresh_unsubscribe = None

        for unsubscribe in reversed(self._registry_unsubscribers):
            unsubscribe()

        self._registry_unsubscribers.clear()
        self._inventory_listeners.clear()

        await self._subscriptions.async_unload()

        self._inventory = None
        self._is_setup = False

    @callback
    def async_add_inventory_listener(
        self,
        listener: InventoryListener,
    ) -> Callable[[], None]:
        """Register a callback for inventory updates."""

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
    def subscribe_state_changes(
        self,
        entity_ids: Iterable[str],
        listener: StateChangeListener,
    ) -> Callable[[], None]:
        """Subscribe to state changes through the shared subscription manager."""

        if not self._is_setup:
            raise RuntimeError(
                "Cannot subscribe before the data manager is set up"
            )

        return self._subscriptions.subscribe(
            entity_ids,
            listener,
        )

    @callback
    def _async_registry_changed(self, event: Event) -> None:
        """Schedule one inventory refresh for a group of registry changes."""

        if not self._is_setup:
            return

        if self._pending_refresh_unsubscribe is not None:
            return

        self._pending_refresh_unsubscribe = async_call_later(
            self.hass,
            REGISTRY_REFRESH_DELAY,
            self._async_refresh_inventory,
        )

    @callback
    def _async_refresh_inventory(self, now: datetime) -> None:
        """Rebuild inventory after the registry update delay."""

        self._pending_refresh_unsubscribe = None

        if not self._is_setup:
            return

        try:
            inventory = Inventory.from_home_assistant(self.hass)
        except Exception:
            _LOGGER.exception(
                "Failed to refresh AreaGuard inventory"
            )
            return

        self._inventory = inventory

        for listener in tuple(self._inventory_listeners.values()):
            try:
                listener(inventory)
            except Exception:
                _LOGGER.exception(
                    "AreaGuard inventory listener failed"
                )
