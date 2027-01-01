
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
from .helpers import get_entry_settings
from .coordinator_adapter import AreaGuardCoordinatorAdapter


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up AreaGuard sensors."""

    coordinator: AreaGuardCoordinatorAdapter = hass.data[DOMAIN][entry.entry_id]

    entities = [
        AreaGuardBatteryCountSensor(coordinator, entry),
        AreaGuardBatteryWarningSensor(coordinator, entry),
        AreaGuardBatteryCriticalSensor(coordinator, entry),
    ]

    settings = get_entry_settings(entry)

    if settings.get(CONF_MONITOR_AVAILABILITY, True):
        entities.extend([
            AreaGuardOfflineBatterySensor(coordinator, entry),
            AreaGuardOfflineDeviceSensor(coordinator, entry),
        ])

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
    ) -> None:
        """Initialize the sensor."""

        super().__init__(coordinator)

        self._entry = entry

    @property
    def device_info(self) -> DeviceInfo:
        """Group all sensors of this AreaGuard entry into one device."""

        settings = get_entry_settings(self._entry)

        device_info = {
            "identifiers": {
                (DOMAIN, self._entry.entry_id),
            },
            "name": f"AreaGuard – {self._entry.title}",
            "manufacturer": "AreaGuard",
            "model": "Area Monitoring",
        }

        area_registry = ar.async_get(self.hass)

        if settings.get(CONF_IS_CENTRAL, False):
            area = next(
                (
                    area
                    for area in area_registry.areas.values()
                    if area.name.casefold() == "zentral"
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

        settings = get_entry_settings(self._entry)
        area_id = settings.get(CONF_AREA_ID)

        area_registry = ar.async_get(self.hass)
        area = area_registry.areas.get(area_id) if area_id else None

        is_central = settings.get(CONF_IS_CENTRAL, False)

        attributes = {
            "area_guard_entry_id": self._entry.entry_id,
            "area_guard_area_id": area_id,
            "area_guard_area_name": area.name if area else None,
            "area_guard_area_exists": is_central or area is not None,
            "area_guard_instance_name": self._entry.title,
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

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_battery_count"


class AreaGuardBatteryWarningSensor(AreaGuardBaseSensor):
    """Sensor showing the number of low battery entities."""

    _attr_translation_key = "battery_warnings"
    _attr_icon = "mdi:battery-alert"
    _sensor_type = "battery_warnings"
    _data_key = "warning_count"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_battery_warnings"


class AreaGuardBatteryCriticalSensor(AreaGuardBaseSensor):
    """Sensor showing the number of critically low batteries."""

    _attr_translation_key = "battery_critical"
    _attr_icon = "mdi:battery-alert-variant-outline"
    _sensor_type = "battery_critical"
    _data_key = "critical_count"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_battery_critical"


class AreaGuardOfflineBatterySensor(AreaGuardBaseSensor):
    """Sensor showing unavailable battery entities."""

    _attr_translation_key = "offline_batteries"
    _attr_icon = "mdi:battery-off"
    _sensor_type = "offline_batteries"
    _data_key = "offline_battery_count"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_offline_batteries"


class AreaGuardOfflineDeviceSensor(AreaGuardBaseSensor):
    """Sensor showing completely unavailable devices."""

    _attr_translation_key = "offline_devices"
    _sensor_type = "offline_devices"
    _data_key = "offline_device_count"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_offline_devices"
