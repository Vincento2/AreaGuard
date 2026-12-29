
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_AREA_ID,
    CONF_IS_CENTRAL,
    CONF_BATTERY_WARNING,
    CONF_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    DEFAULT_BATTERY_CRITICAL,
)
from .helpers import get_entry_settings


async def get_area_sensor_entities(hass: HomeAssistant, entry):
    """Ermittelt alle überwachten Entitäten eines Bereichs oder zentral."""

    settings = get_entry_settings(entry)

    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)

    area_entities = []

    for entity in entity_registry.entities.values():

        # Home Assistant Companion App vollständig ausschließen
        if entity.platform == "mobile_app":
            continue

        if settings.get(CONF_IS_CENTRAL, False):
            area_entities.append(entity.entity_id)
            continue

        entity_area_id = entity.area_id

        if entity_area_id is None and entity.device_id:
            device = device_registry.async_get(entity.device_id)

            if device is not None:
                entity_area_id = device.area_id

        if entity_area_id == settings[CONF_AREA_ID]:
            area_entities.append(entity.entity_id)

    return area_entities


async def get_battery_entities(hass: HomeAssistant, entry):
    """Ermittelt Batterie-Entitäten eines Bereichs oder zentral."""

    area_entities = await get_area_sensor_entities(hass, entry)

    battery_entities = []

    for entity_id in area_entities:

        if not entity_id.startswith("sensor."):
            continue

        state = hass.states.get(entity_id)

        if state is None:
            continue

        if state.attributes.get("device_class") == "battery":
            battery_entities.append(entity_id)

    return battery_entities


async def get_low_battery_entities(hass: HomeAssistant, entry):
    """Ermittelt Batteriegeräte im Warnbereich."""

    settings = get_entry_settings(entry)

    warning_threshold = settings.get(
        CONF_BATTERY_WARNING,
        DEFAULT_BATTERY_WARNING,
    )

    critical_threshold = settings.get(
        CONF_BATTERY_CRITICAL,
        DEFAULT_BATTERY_CRITICAL,
    )

    battery_entities = await get_battery_entities(hass, entry)

    low_battery_entities = []

    for entity_id in battery_entities:

        state = hass.states.get(entity_id)

        if state is None:
            continue

        try:
            battery_level = float(state.state)
        except (TypeError, ValueError):
            continue

        if critical_threshold < battery_level <= warning_threshold:
            low_battery_entities.append(entity_id)

    return low_battery_entities


async def get_critical_battery_entities(hass: HomeAssistant, entry):
    """Ermittelt Batteriegeräte am oder unterhalb des kritischen Grenzwertes."""

    settings = get_entry_settings(entry)

    critical_threshold = settings.get(
        CONF_BATTERY_CRITICAL,
        DEFAULT_BATTERY_CRITICAL,
    )

    battery_entities = await get_battery_entities(hass, entry)

    critical_battery_entities = []

    for entity_id in battery_entities:

        state = hass.states.get(entity_id)

        if state is None:
            continue

        try:
            battery_level = float(state.state)
        except (TypeError, ValueError):
            continue

        if battery_level <= critical_threshold:
            critical_battery_entities.append(entity_id)

    return critical_battery_entities


async def get_offline_battery_entities(hass: HomeAssistant, entry):
    """Ermittelt Batterie-Entitäten mit dem Zustand unavailable."""

    battery_entities = await get_battery_entities(hass, entry)

    offline_entities = []

    for entity_id in battery_entities:

        state = hass.states.get(entity_id)

        if state is not None and state.state == "unavailable":
            offline_entities.append(entity_id)

    return offline_entities


async def get_offline_devices(hass: HomeAssistant, entry):
    """Ermittelt Geräte, deren sämtliche Entitäten unavailable sind."""

    battery_entities = await get_battery_entities(hass, entry)

    entity_registry = er.async_get(hass)

    battery_device_ids = set()
    standalone_batteries = []

    for entity_id in battery_entities:

        entity = entity_registry.async_get(entity_id)

        if entity is None:
            continue

        if entity.device_id:
            battery_device_ids.add(entity.device_id)
        else:
            standalone_batteries.append(entity_id)

    offline_devices = []

    for device_id in battery_device_ids:

        device_entities = [
            entity.entity_id
            for entity in entity_registry.entities.values()
            if entity.device_id == device_id
        ]

        if not device_entities:
            continue

        all_unavailable = all(
            hass.states.get(entity_id) is not None
            and hass.states.get(entity_id).state == "unavailable"
            for entity_id in device_entities
        )

        if all_unavailable:
            offline_devices.append(device_id)

    for entity_id in standalone_batteries:

        state = hass.states.get(entity_id)

        if state is not None and state.state == "unavailable":
            offline_devices.append(entity_id)

    return offline_devices
