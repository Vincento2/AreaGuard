
from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, Event
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.device_registry import DeviceInfo

from .const import (
    DOMAIN,
    CONF_AREA_ID,
    CONF_IS_CENTRAL,
    CONF_MONITOR_AVAILABILITY,
    CONF_BATTERY_WARNING,
    CONF_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    DEFAULT_BATTERY_CRITICAL,
)
from .helpers import get_entry_settings

from .battery import (
    get_area_sensor_entities,
    get_battery_entities,
    get_low_battery_entities,
    get_critical_battery_entities,
    get_offline_battery_entities,
    get_offline_devices,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
):
    """Set up AreaGuard sensors."""

    settings = get_entry_settings(entry)

    entities = [
        AreaGuardBatteryCountSensor(entry),
        AreaGuardBatteryWarningSensor(entry),
        AreaGuardBatteryCriticalSensor(entry),
    ]

    if settings.get(CONF_MONITOR_AVAILABILITY, True):
        entities.extend([
            AreaGuardOfflineBatterySensor(entry),
            AreaGuardOfflineDeviceSensor(entry),
        ])

    async_add_entities(entities)


class AreaGuardBaseSensor(SensorEntity):
    """Base class for AreaGuard sensors."""

    _sensor_type = "unknown"

    def __init__(self, entry):
        self._entry = entry
        self._area_sensor_entities = []
        self._unsub_state_listener = None
        self._battery_details = []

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
            attributes["area_guard_batteries"] = self._battery_details

        return attributes

    async def async_added_to_hass(self):
        """Start monitoring the selected area or all entities centrally."""

        await self._refresh_entities()

        self.async_on_remove(
            self.hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED,
                self._async_registry_changed,
            )
        )

        self.async_on_remove(
            self.hass.bus.async_listen(
                dr.EVENT_DEVICE_REGISTRY_UPDATED,
                self._async_registry_changed,
            )
        )

        self.async_on_remove(
            self.hass.bus.async_listen(
                "area_registry_updated",
                self._async_registry_changed,
            )
        )

        await self.async_update()
        self.async_write_ha_state()

    async def _refresh_entities(self):
        """Refresh the monitored entities."""

        if self._unsub_state_listener is not None:
            self._unsub_state_listener()
            self._unsub_state_listener = None

        self._area_sensor_entities = await get_area_sensor_entities(
            self.hass,
            self._entry,
        )

        self._unsub_state_listener = async_track_state_change_event(
            self.hass,
            self._area_sensor_entities,
            self._async_state_changed,
        )

    async def _async_registry_changed(self, event: Event):
        """React to changes in the area, device or entity registry."""

        await self._refresh_entities()
        await self.async_update()
        self.async_write_ha_state()

    async def _async_state_changed(self, event: Event):
        """React to state changes."""

        await self.async_update()
        self.async_write_ha_state()


class AreaGuardBatteryCountSensor(AreaGuardBaseSensor):
    """Sensor showing the number of battery entities."""

    _attr_has_entity_name = True
    _attr_translation_key = "battery_count"
    _attr_icon = "mdi:battery"
    _sensor_type = "battery_count"

    def __init__(self, entry):
        super().__init__(entry)
        self._attr_native_value = 0
        self._attr_unique_id = f"{entry.entry_id}_battery_count"

    async def async_update(self):
        """Update battery count and detailed battery information."""

        battery_entities = await get_battery_entities(
            self.hass,
            self._entry,
        )

        self._attr_native_value = len(battery_entities)

        settings = get_entry_settings(self._entry)

        warning_threshold = settings.get(
            CONF_BATTERY_WARNING,
            DEFAULT_BATTERY_WARNING,
        )

        critical_threshold = settings.get(
            CONF_BATTERY_CRITICAL,
            DEFAULT_BATTERY_CRITICAL,
        )

        entity_registry = er.async_get(self.hass)
        device_registry = dr.async_get(self.hass)
        area_registry = ar.async_get(self.hass)

        battery_details = []

        for entity_id in battery_entities:
            state = self.hass.states.get(entity_id)

            if state is None:
                continue

            entity_entry = entity_registry.async_get(entity_id)

            device = None

            if entity_entry and entity_entry.device_id:
                device = device_registry.async_get(
                    entity_entry.device_id
                )

            device_name = None

            if device:
                device_name = device.name_by_user or device.name

            entity_name = (
                state.attributes.get("friendly_name")
                or (entity_entry.name if entity_entry else None)
                or (entity_entry.original_name if entity_entry else None)
                or entity_id
            )

            name = device_name or entity_name

            # Individuelle Sensor-Zuordnung hat Vorrang.
            # Ohne individuelle Zuordnung wird der Gerätebereich verwendet.
            area_id = (
                entity_entry.area_id
                if entity_entry and entity_entry.area_id
                else (device.area_id if device else None)
            )

            area = (
                area_registry.async_get_area(area_id)
                if area_id
                else None
            )

            try:
                battery_level = float(state.state)
            except (TypeError, ValueError):
                battery_level = None

            if state.state == "unavailable":
                status = "unavailable"
            elif state.state == "unknown":
                status = "unknown"
            elif battery_level is None:
                status = "unknown"
            elif battery_level <= critical_threshold:
                status = "critical"
            elif battery_level <= warning_threshold:
                status = "warning"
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
                "device_id": (
                    entity_entry.device_id
                    if entity_entry
                    else None
                ),
                "area_id": area_id,
                "area_name": area.name if area else None,
                "battery_level": battery_level,
                "unit": state.attributes.get(
                    "unit_of_measurement",
                    "%",
                ),
                "status": status,
            })

        self._battery_details = sorted(
            battery_details,
            key=lambda item: item["name"].lower(),
        )


class AreaGuardBatteryWarningSensor(AreaGuardBaseSensor):
    """Sensor showing the number of low battery entities."""

    _attr_has_entity_name = True
    _attr_translation_key = "battery_warnings"
    _attr_icon = "mdi:battery-alert"
    _sensor_type = "battery_warnings"

    def __init__(self, entry):
        super().__init__(entry)
        self._attr_native_value = 0
        self._attr_unique_id = f"{entry.entry_id}_battery_warnings"

    async def async_update(self):
        low_battery_entities = await get_low_battery_entities(
            self.hass,
            self._entry,
        )
        self._attr_native_value = len(low_battery_entities)


class AreaGuardBatteryCriticalSensor(AreaGuardBaseSensor):
    """Sensor showing the number of critically low batteries."""

    _attr_has_entity_name = True
    _attr_translation_key = "battery_critical"
    _attr_icon = "mdi:battery-alert-variant-outline"
    _sensor_type = "battery_critical"

    def __init__(self, entry):
        super().__init__(entry)
        self._attr_native_value = 0
        self._attr_unique_id = f"{entry.entry_id}_battery_critical"

    async def async_update(self):
        critical_battery_entities = await get_critical_battery_entities(
            self.hass,
            self._entry,
        )
        self._attr_native_value = len(critical_battery_entities)


class AreaGuardOfflineBatterySensor(AreaGuardBaseSensor):
    """Sensor showing unavailable battery entities."""

    _attr_has_entity_name = True
    _attr_translation_key = "offline_batteries"
    _attr_icon = "mdi:battery-off"
    _sensor_type = "offline_batteries"

    def __init__(self, entry):
        super().__init__(entry)
        self._attr_native_value = 0
        self._attr_unique_id = f"{entry.entry_id}_offline_batteries"

    async def async_update(self):
        offline_entities = await get_offline_battery_entities(
            self.hass,
            self._entry,
        )
        self._attr_native_value = len(offline_entities)


class AreaGuardOfflineDeviceSensor(AreaGuardBaseSensor):
    """Sensor showing completely unavailable devices."""

    _attr_has_entity_name = True
    _attr_translation_key = "offline_devices"
    _sensor_type = "offline_devices"

    def __init__(self, entry):
        super().__init__(entry)
        self._attr_native_value = 0
        self._attr_unique_id = f"{entry.entry_id}_offline_devices"

    async def async_update(self):
        offline_devices = await get_offline_devices(
            self.hass,
            self._entry,
        )
        self._attr_native_value = len(offline_devices)
