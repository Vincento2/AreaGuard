"""AreaGuard sensor platform."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    CONF_AREA_ID,
    CONF_IS_CENTRAL,
    CONF_MONITOR_AVAILABILITY,
)
from .data.context import AreaGuardAreaContext
from .coordinator_adapter import AreaGuardCoordinatorAdapter


CENTRAL_AREA_NAME = "Zentral"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up AreaGuard sensors for all active monitoring contexts."""

    runtime = entry.runtime_data

    if runtime is None:
        raise RuntimeError(
            "AreaGuard runtime is not initialized"
        )

    registered_subentries = getattr(entry, "subentries", {})

    for runtime_id, area_context in runtime.area_contexts.items():
        coordinator = runtime.coordinators.get(runtime_id)

        # A context without an active battery coordinator has no
        # battery sensors to register.
        if coordinator is None:
            continue

        entities = [
            AreaGuardBatteryCountSensor(
                coordinator,
                entry,
                area_context,
            ),
            AreaGuardBatteryWarningSensor(
                coordinator,
                entry,
                area_context,
            ),
            AreaGuardBatteryCriticalSensor(
                coordinator,
                entry,
                area_context,
            ),
        ]

        if area_context.data.get(CONF_MONITOR_AVAILABILITY, True):
            entities.extend([
                AreaGuardOfflineBatterySensor(
                    coordinator,
                    entry,
                    area_context,
                ),
                AreaGuardOfflineDeviceSensor(
                    coordinator,
                    entry,
                    area_context,
                ),
            ])

        if runtime_id in registered_subentries:
            async_add_entities(
                entities,
                config_subentry_id=runtime_id,
            )
        else:
            # Transitional compatibility for legacy ConfigEntries.
            async_add_entities(entities)


class AreaGuardBaseSensor(CoordinatorEntity, SensorEntity):
    """Base class for all AreaGuard sensors."""

    _attr_has_entity_name = True
    _sensor_type = "unknown"
    _data_key = ""

    def __init__(
        self,
        coordinator: AreaGuardCoordinatorAdapter,
        entry: ConfigEntry,
        area_context: AreaGuardAreaContext,
    ) -> None:
        """Initialize the sensor."""

        super().__init__(coordinator)

        self._entry = entry
        self._area_context = area_context

    @property
    def device_info(self) -> DeviceInfo:
        """Group all sensors of this monitoring instance into one device."""

        settings = self._area_context.data

        device_info = {
            "identifiers": {
                (DOMAIN, self._area_context.entry_id),
            },
            "name": f"AreaGuard – {self._area_context.title}",
            "manufacturer": "AreaGuard",
            "model": "Area Monitoring",
        }

        area_registry = ar.async_get(self.hass)

        if settings.get(CONF_IS_CENTRAL, False):
            area = next(
                (
                    area
                    for area in area_registry.areas.values()
                    if area.name.casefold() == CENTRAL_AREA_NAME.casefold()
                ),
                None,
            )
        else:
            area_id = settings.get(CONF_AREA_ID)
            area = (
                area_registry.async_get_area(area_id)
                if area_id
                else None
            )

        if area:
            device_info["suggested_area"] = area.name

        return DeviceInfo(**device_info)

    @property
    def extra_state_attributes(self):
        """Expose metadata and battery details for card discovery."""

        settings = self._area_context.data
        area_id = settings.get(CONF_AREA_ID)

        area_registry = ar.async_get(self.hass)
        area = area_registry.areas.get(area_id) if area_id else None

        is_central = settings.get(CONF_IS_CENTRAL, False)

        attributes = {
            "area_guard_entry_id": self._area_context.entry_id,
            "area_guard_area_id": area_id,
            "area_guard_area_name": area.name if area else None,
            "area_guard_area_exists": is_central or area is not None,
            "area_guard_instance_name": self._area_context.title,
            "area_guard_sensor_type": self._sensor_type,
            "area_guard_is_central": is_central,
        }

        if self._sensor_type == "battery_count":
            attributes["area_guard_batteries"] = (
                self.coordinator.data["battery_details"]
            )

        return attributes

    @property
    def native_value(self):
        """Return the value calculated by the coordinator."""

        return self.coordinator.data[self._data_key]


class AreaGuardBatteryCountSensor(AreaGuardBaseSensor):
    """Sensor showing the number of battery entities."""

    _attr_translation_key = "battery_count"
    _attr_icon = "mdi:battery"
    _sensor_type = "battery_count"
    _data_key = "battery_count"

    def __init__(self, coordinator, entry, area_context):
        super().__init__(coordinator, entry, area_context)
        self._attr_unique_id = (
            f"{area_context.entry_id}_battery_count"
        )


class AreaGuardBatteryWarningSensor(AreaGuardBaseSensor):
    """Sensor showing the number of low battery entities."""

    _attr_translation_key = "battery_warnings"
    _attr_icon = "mdi:battery-alert"
    _sensor_type = "battery_warnings"
    _data_key = "warning_count"

    def __init__(self, coordinator, entry, area_context):
        super().__init__(coordinator, entry, area_context)
        self._attr_unique_id = (
            f"{area_context.entry_id}_battery_warnings"
        )


class AreaGuardBatteryCriticalSensor(AreaGuardBaseSensor):
    """Sensor showing the number of critically low batteries."""

    _attr_translation_key = "battery_critical"
    _attr_icon = "mdi:battery-alert-variant-outline"
    _sensor_type = "battery_critical"
    _data_key = "critical_count"

    def __init__(self, coordinator, entry, area_context):
        super().__init__(coordinator, entry, area_context)
        self._attr_unique_id = (
            f"{area_context.entry_id}_battery_critical"
        )


class AreaGuardOfflineBatterySensor(AreaGuardBaseSensor):
    """Sensor showing unavailable battery entities."""

    _attr_translation_key = "offline_batteries"
    _attr_icon = "mdi:battery-off"
    _sensor_type = "offline_batteries"
    _data_key = "offline_battery_count"

    def __init__(self, coordinator, entry, area_context):
        super().__init__(coordinator, entry, area_context)
        self._attr_unique_id = (
            f"{area_context.entry_id}_offline_batteries"
        )


class AreaGuardOfflineDeviceSensor(AreaGuardBaseSensor):
    """Sensor showing completely unavailable devices."""

    _attr_translation_key = "offline_devices"
    _sensor_type = "offline_devices"
    _data_key = "offline_device_count"

    def __init__(self, coordinator, entry, area_context):
        super().__init__(coordinator, entry, area_context)
        self._attr_unique_id = (
            f"{area_context.entry_id}_offline_devices"
        )