"""Shared event-driven data coordinator for AreaGuard."""

import logging
import math
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    CONF_AREA_ID,
    CONF_IS_CENTRAL,
    CONF_BATTERY_WARNING,
    CONF_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    DEFAULT_BATTERY_CRITICAL,
    DOMAIN,
)
from .helpers import get_entry_settings


_LOGGER = logging.getLogger(__name__)


class AreaGuardCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinate all battery data for one AreaGuard entry."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the coordinator."""

        self.entry = entry

        self._battery_entities: dict[str, Any] = {}
        self._device_entities_by_id: dict[str, list[Any]] = {}
        self._standalone_batteries: set[str] = set()

        self._unsub_state_listener = None
        self._unsub_entity_registry = None
        self._unsub_device_registry = None
        self._unsub_area_registry = None

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_method=self._async_update_data,
            update_interval=None,
        )

    async def async_setup(self) -> None:
        """Set up listeners and perform the initial calculation."""

        await self._async_refresh_monitored_entities()

        self._unsub_entity_registry = self.hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED,
            self._async_registry_changed,
        )

        self._unsub_device_registry = self.hass.bus.async_listen(
            dr.EVENT_DEVICE_REGISTRY_UPDATED,
            self._async_registry_changed,
        )

        self._unsub_area_registry = self.hass.bus.async_listen(
            "area_registry_updated",
            self._async_registry_changed,
        )

        await self.async_config_entry_first_refresh()

    async def async_unload(self) -> None:
        """Remove all registered listeners and cached registry entries."""

        self._remove_state_listener()

        if self._unsub_entity_registry is not None:
            self._unsub_entity_registry()
            self._unsub_entity_registry = None

        if self._unsub_device_registry is not None:
            self._unsub_device_registry()
            self._unsub_device_registry = None

        if self._unsub_area_registry is not None:
            self._unsub_area_registry()
            self._unsub_area_registry = None

        self._battery_entities.clear()
        self._device_entities_by_id.clear()
        self._standalone_batteries.clear()

    def _remove_state_listener(self) -> None:
        """Remove the current state listener."""

        if self._unsub_state_listener is not None:
            self._unsub_state_listener()
            self._unsub_state_listener = None

    def _get_entity_area_id(
        self,
        entity,
        device_registry,
    ) -> str | None:
        """Return the effective area of an entity."""

        if entity.area_id:
            return entity.area_id

        if entity.device_id:
            device = device_registry.async_get(entity.device_id)

            if device is not None:
                return device.area_id

        return None

    def _is_entity_in_scope(
        self,
        entity,
        settings: dict[str, Any],
        device_registry,
    ) -> bool:
        """Check whether an entity belongs to this AreaGuard entry."""

        if entity.platform == "mobile_app":
            return False

        if not entity.entity_id.startswith("sensor."):
            return False

        if entity.disabled_by is not None:
            return False

        if settings.get(CONF_IS_CENTRAL, False):
            return True

        area_id = self._get_entity_area_id(
            entity,
            device_registry,
        )

        return area_id == settings.get(CONF_AREA_ID)

    def _is_battery_entity(self, entity) -> bool:
        """Identify battery entities even before their first state exists."""

        original_device_class = getattr(
            entity,
            "original_device_class",
            None,
        )

        if original_device_class == "battery":
            return True

        state = self.hass.states.get(entity.entity_id)

        return (
            state is not None
            and state.attributes.get("device_class") == "battery"
        )

    async def _async_refresh_monitored_entities(self) -> None:
        """Rebuild cached batteries, device siblings and the state listener."""

        self._remove_state_listener()

        settings = get_entry_settings(self.entry)
        entity_registry = er.async_get(self.hass)
        device_registry = dr.async_get(self.hass)

        battery_entities = {}
        device_entities_by_id = {}
        standalone_batteries = set()
        monitored_entities = set()

        # The full entity registry is scanned only on setup or registry changes.
        for entity in entity_registry.entities.values():
            if not self._is_entity_in_scope(
                entity,
                settings,
                device_registry,
            ):
                continue

            if not self._is_battery_entity(entity):
                continue

            battery_entities[entity.entity_id] = entity
            monitored_entities.add(entity.entity_id)

            if entity.device_id is None:
                standalone_batteries.add(entity.entity_id)
                continue

            if entity.device_id not in device_entities_by_id:
                # Disabled entities are intentionally excluded: they do not
                # participate in the device availability calculation.
                device_entities = [
                    device_entity
                    for device_entity in er.async_entries_for_device(
                        entity_registry,
                        entity.device_id,
                    )
                    if device_entity.disabled_by is None
                ]

                device_entities_by_id[entity.device_id] = device_entities

                for device_entity in device_entities:
                    monitored_entities.add(device_entity.entity_id)

        self._battery_entities = battery_entities
        self._device_entities_by_id = device_entities_by_id
        self._standalone_batteries = standalone_batteries

        if monitored_entities:
            self._unsub_state_listener = async_track_state_change_event(
                self.hass,
                list(monitored_entities),
                self._async_state_changed,
            )

    async def _async_registry_changed(self, event: Event) -> None:
        """React to entity, device or area registry changes."""

        await self._async_refresh_monitored_entities()
        await self.async_request_refresh()

    async def _async_state_changed(self, event: Event) -> None:
        """React to relevant state changes."""

        await self.async_request_refresh()

    async def _async_update_data(self) -> dict[str, Any]:
        """Calculate all battery information using cached registry data."""

        settings = get_entry_settings(self.entry)

        warning_threshold = settings.get(
            CONF_BATTERY_WARNING,
            DEFAULT_BATTERY_WARNING,
        )

        critical_threshold = settings.get(
            CONF_BATTERY_CRITICAL,
            DEFAULT_BATTERY_CRITICAL,
        )

        device_registry = dr.async_get(self.hass)
        area_registry = ar.async_get(self.hass)

        battery_entities = set()
        warning_entities = set()
        critical_entities = set()
        offline_battery_entities = set()
        offline_devices = set()
        device_recovery_ready = {}
        battery_details = []

        for entity_id, entity in self._battery_entities.items():
            state = self.hass.states.get(entity_id)

            battery_entities.add(entity_id)

            device = (
                device_registry.async_get(entity.device_id)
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
                device_registry,
            )

            area = (
                area_registry.async_get_area(area_id)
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

        # Calculate device availability and recovery readiness from the
        # sibling entities cached above.
        for device_id, device_entities in self._device_entities_by_id.items():
            states = [
                self.hass.states.get(entity.entity_id)
                for entity in device_entities
            ]

            # A device is ready for recovery as soon as at least one entity
            # has a state other than unavailable.
            # An unknown state therefore counts as a recovery signal.
            device_recovery_ready[device_id] = bool(states) and any(
                state is not None and state.state != "unavailable"
                for state in states
            )

            # A device is considered offline only when all monitored sibling
            # entities have an unavailable state.
            all_unavailable = bool(states) and all(
                state is not None and state.state == "unavailable"
                for state in states
            )

            if all_unavailable:
                offline_devices.add(device_id)

        # Standalone battery entities have no associated device.
        for entity_id in self._standalone_batteries:
            state = self.hass.states.get(entity_id)

            if state is not None and state.state == "unavailable":
                offline_devices.add(entity_id)

        battery_details.sort(
            key=lambda item: (item["name"].casefold(), item["entity_id"])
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


async def async_setup_area_guard_coordinator(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> AreaGuardCoordinator:
    """Create and initialize an AreaGuard coordinator."""

    coordinator = AreaGuardCoordinator(hass, entry)

    await coordinator.async_setup()

    return coordinator