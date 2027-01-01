"""Battery monitoring module for AreaGuard."""

import logging
import math
from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.core import Event, HomeAssistant, callback

from ..const import (
    CONF_AREA_ID,
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_IS_CENTRAL,
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
)
from ..data.context import AreaGuardAreaContext
from ..data.data_manager import AreaGuardDataManager
from ..data.inventory import Inventory
from ..data.models import EntityRecord
from .base import MonitoringModule

_LOGGER = logging.getLogger(__name__)

BatteryData = dict[str, Any]
BatteryDataListener = Callable[[BatteryData], None]


class BatteryMonitoringModule(MonitoringModule):
    """Monitor battery levels and device availability for one area."""

    module_id = "battery"

    def __init__(
        self,
        hass: HomeAssistant,
        entry,
        data_manager: AreaGuardDataManager,
        context: AreaGuardAreaContext | None = None,
    ) -> None:
        """Initialize the battery monitoring module."""

        super().__init__(
            hass,
            entry,
            context,
        )

        self.data_manager = data_manager

        self._battery_entities: dict[str, EntityRecord] = {}
        self._device_entities_by_id: dict[
            str,
            tuple[EntityRecord, ...],
        ] = {}
        self._standalone_batteries: set[str] = set()

        self._unsub_inventory_listener: Callable[[], None] | None = None
        self._unsub_state_listener: Callable[[], None] | None = None

        self._listeners: dict[object, BatteryDataListener] = {}

        self._data: BatteryData | None = None
        self._is_setup = False

    @property
    def data(self) -> BatteryData:
        """Return the latest battery monitoring data."""

        if self._data is None:
            raise RuntimeError(
                "Battery monitoring module has not been set up"
            )

        return self._data

    async def async_setup(self) -> None:
        """Set up inventory and state subscriptions."""

        if self._is_setup:
            return

        self._is_setup = True

        try:
            self._unsub_inventory_listener = (
                self.data_manager.async_add_inventory_listener(
                    self._async_inventory_changed
                )
            )

            self._refresh_monitored_entities(
                self.data_manager.inventory
            )

            self._update_data()

        except Exception:
            await self.async_unload()
            raise

        _LOGGER.debug(
            "Battery monitoring initialized for scope %s with %s batteries",
            self.scope_id,
            len(self._battery_entities),
        )

    async def async_unload(self) -> bool:
        """Remove subscriptions and release module resources."""

        if self._unsub_inventory_listener is not None:
            self._unsub_inventory_listener()
            self._unsub_inventory_listener = None

        if self._unsub_state_listener is not None:
            self._unsub_state_listener()
            self._unsub_state_listener = None

        self._listeners.clear()

        self._battery_entities.clear()
        self._device_entities_by_id.clear()
        self._standalone_batteries.clear()

        self._data = None
        self._is_setup = False

        return True

    @callback
    def add_listener(
        self,
        listener: BatteryDataListener,
    ) -> Callable[[], None]:
        """Subscribe to battery monitoring data updates."""

        if not self._is_setup:
            raise RuntimeError(
                "Cannot subscribe before battery monitoring is set up"
            )

        listener_id = object()
        self._listeners[listener_id] = listener

        @callback
        def unsubscribe() -> None:
            """Remove this data listener."""

            self._listeners.pop(listener_id, None)

        return unsubscribe

    @callback
    def _async_inventory_changed(
        self,
        inventory: Inventory,
    ) -> None:
        """React to changes in the shared Home Assistant inventory."""

        if not self._is_setup:
            return

        self._refresh_monitored_entities(inventory)
        self._update_data()

    @callback
    def _async_state_changed(self, event: Event) -> None:
        """React to relevant entity state changes."""

        if not self._is_setup:
            return

        self._update_data()

    def _get_entity_area_id(
        self,
        entity: EntityRecord,
        inventory: Inventory,
    ) -> str | None:
        """Return the effective area of an entity."""

        if entity.area_id:
            return entity.area_id

        if entity.device_id:
            device = inventory.get_device(entity.device_id)

            if device is not None:
                return (
                    device.effective_area_id
                    or device.area_id
                )

        return entity.effective_area_id

    def _is_entity_in_scope(
        self,
        entity: EntityRecord,
        inventory: Inventory,
        settings: Mapping[str, Any],
    ) -> bool:
        """Check whether an entity belongs to this monitoring instance."""

        if entity.platform == "mobile_app":
            return False

        if entity.domain != "sensor":
            return False

        if entity.disabled_by is not None:
            return False

        if settings.get(CONF_IS_CENTRAL, False):
            return True

        area_id = self._get_entity_area_id(
            entity,
            inventory,
        )

        return area_id == settings.get(CONF_AREA_ID)

    def _is_battery_entity(self, entity: EntityRecord) -> bool:
        """Identify battery entities even before their first state exists."""

        if entity.original_device_class == "battery":
            return True

        state = self.data_manager.get_state(entity.entity_id)

        return (
            state is not None
            and state.attributes.get("device_class") == "battery"
        )

    def _refresh_monitored_entities(
        self,
        inventory: Inventory,
    ) -> None:
        """Rebuild battery caches and shared state subscriptions."""

        if self._unsub_state_listener is not None:
            self._unsub_state_listener()
            self._unsub_state_listener = None

        settings = self.settings

        battery_entities: dict[str, EntityRecord] = {}
        device_entities_by_id: dict[
            str,
            tuple[EntityRecord, ...],
        ] = {}
        standalone_batteries: set[str] = set()
        monitored_entity_ids: set[str] = set()

        # The shared inventory is used instead of scanning Home Assistant
        # registries independently in every monitoring module.
        for entity in inventory.entities:
            if not self._is_entity_in_scope(
                entity,
                inventory,
                settings,
            ):
                continue

            if not self._is_battery_entity(entity):
                continue

            battery_entities[entity.entity_id] = entity
            monitored_entity_ids.add(entity.entity_id)

            if entity.device_id is None:
                standalone_batteries.add(entity.entity_id)
                continue

            if entity.device_id not in device_entities_by_id:
                # Disabled sibling entities are intentionally excluded,
                # matching the previous coordinator implementation.
                device_entities = tuple(
                    device_entity
                    for device_entity in inventory.get_entities_for_device(
                        entity.device_id
                    )
                    if device_entity.disabled_by is None
                )

                device_entities_by_id[entity.device_id] = device_entities

                for device_entity in device_entities:
                    monitored_entity_ids.add(device_entity.entity_id)

        self._battery_entities = battery_entities
        self._device_entities_by_id = device_entities_by_id
        self._standalone_batteries = standalone_batteries

        if monitored_entity_ids:
            self._unsub_state_listener = (
                self.data_manager.subscribe_state_changes(
                    monitored_entity_ids,
                    self._async_state_changed,
                )
            )

        _LOGGER.debug(
            "Battery inventory refreshed for scope %s: "
            "%s batteries, %s devices, %s tracked entities",
            self.scope_id,
            len(battery_entities),
            len(device_entities_by_id),
            len(monitored_entity_ids),
        )

    def _calculate_data(self) -> BatteryData:
        """Calculate battery levels, offline states and recovery readiness."""

        settings = self.settings

        warning_threshold = settings.get(
            CONF_BATTERY_WARNING,
            DEFAULT_BATTERY_WARNING,
        )

        critical_threshold = settings.get(
            CONF_BATTERY_CRITICAL,
            DEFAULT_BATTERY_CRITICAL,
        )

        inventory = self.data_manager.inventory

        battery_entities = set()
        warning_entities = set()
        critical_entities = set()
        offline_battery_entities = set()
        offline_devices = set()

        device_recovery_ready: dict[str, bool] = {}
        battery_details = []

        for entity_id, entity in self._battery_entities.items():
            state = self.data_manager.get_state(entity_id)

            battery_entities.add(entity_id)

            device = (
                inventory.get_device(entity.device_id)
                if entity.device_id
                else None
            )

            device_name = None

            if device is not None:
                device_name = device.name_by_user or device.name

            entity_name = (
                (
                    state.attributes.get("friendly_name")
                    if state is not None
                    else None
                )
                or entity.name
                or entity.original_name
                or entity_id
            )

            name = device_name or entity_name

            area_id = self._get_entity_area_id(
                entity,
                inventory,
            )

            area = (
                inventory.get_area(area_id)
                if area_id
                else None
            )

            battery_level = None

            if state is None:
                status = "unknown"

            elif state.state == "unavailable":
                status = "unavailable"
                offline_battery_entities.add(entity_id)

            elif state.state == "unknown":
                status = "unknown"

            else:
                try:
                    parsed_level = float(state.state)
                except (TypeError, ValueError):
                    status = "unknown"
                else:
                    if not math.isfinite(parsed_level):
                        status = "unknown"
                    else:
                        battery_level = parsed_level

                        if battery_level <= critical_threshold:
                            status = "critical"
                            critical_entities.add(entity_id)

                        elif battery_level <= warning_threshold:
                            status = "warning"
                            warning_entities.add(entity_id)

                        else:
                            status = "ok"

            if battery_level is not None:
                battery_level = (
                    int(battery_level)
                    if battery_level.is_integer()
                    else round(battery_level, 1)
                )

            battery_details.append({
                "name": name,
                "entity_name": entity_name,
                "entity_id": entity_id,
                "device_id": entity.device_id,
                "area_id": area_id,
                "area_name": area.name if area else None,
                "battery_level": battery_level,
                "unit": (
                    state.attributes.get("unit_of_measurement", "%")
                    if state is not None
                    else "%"
                ),
                "status": status,
            })

        # Calculate device availability and recovery readiness from
        # all enabled sibling entities of monitored battery devices.
        for device_id, device_entities in self._device_entities_by_id.items():
            states = [
                self.data_manager.get_state(entity.entity_id)
                for entity in device_entities
            ]

            # A device is ready for recovery as soon as at least one
            # entity has a state other than unavailable.
            device_recovery_ready[device_id] = bool(states) and any(
                state is not None and state.state != "unavailable"
                for state in states
            )

            # A device is offline only when all monitored sibling
            # entities have an unavailable state.
            all_unavailable = bool(states) and all(
                state is not None and state.state == "unavailable"
                for state in states
            )

            if all_unavailable:
                offline_devices.add(device_id)

        # Standalone battery entities have no associated device.
        for entity_id in self._standalone_batteries:
            state = self.data_manager.get_state(entity_id)

            if state is not None and state.state == "unavailable":
                offline_devices.add(entity_id)

        battery_details.sort(
            key=lambda item: (
                item["name"].casefold(),
                item["entity_id"],
            )
        )

        return {
            "battery_entities": battery_entities,
            "battery_count": len(battery_entities),
            "warning_entities": warning_entities,
            "warning_count": len(warning_entities),
            "critical_entities": critical_entities,
            "critical_count": len(critical_entities),
            "offline_battery_entities": offline_battery_entities,
            "offline_battery_count": len(offline_battery_entities),
            "offline_devices": offline_devices,
            "offline_device_count": len(offline_devices),
            "battery_details": battery_details,
            "monitored_device_ids": set(self._device_entities_by_id),
            "device_recovery_ready": device_recovery_ready,
        }

    def _update_data(self) -> None:
        """Calculate new data and notify listeners when it changes."""

        new_data = self._calculate_data()

        if new_data == self._data:
            return

        self._data = new_data

        for listener in tuple(self._listeners.values()):
            try:
                listener(new_data)
            except Exception:
                _LOGGER.exception(
                    "Battery monitoring listener failed for scope %s",
                    self.scope_id,
                )