"""Test helpers for AreaGuard."""

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er


def add_sensor_entity(
    hass: HomeAssistant,
    unique_id: str,
    state: str | int | float,
    *,
    platform: str = "areaguard_test",
    area_id: str | None = None,
    device_class: str | None = None,
    unit: str | None = None,
) -> str:
    """Register a sensor entity and add its initial state."""

    entity_registry = er.async_get(hass)
    entity_entry = entity_registry.async_get_or_create(
        "sensor",
        platform,
        unique_id,
        suggested_object_id=unique_id,
    )

    if area_id is not None:
        entity_registry.async_update_entity(
            entity_entry.entity_id,
            area_id=area_id,
        )

    attributes: dict[str, str] = {
        "friendly_name": unique_id.replace("_", " ").title(),
    }

    if device_class is not None:
        attributes["device_class"] = device_class

    if unit is not None:
        attributes["unit_of_measurement"] = unit

    hass.states.async_set(
        entity_entry.entity_id,
        str(state),
        attributes,
    )

    return entity_entry.entity_id


def get_area_guard_sensor_states(
    hass: HomeAssistant,
    config_entry_id: str,
    config_subentry_id: str | None = None,
) -> dict[str, State | None]:
    """Return AreaGuard sensor states indexed by unique ID.

    Optionally restrict the result to one monitoring subentry.
    """

    entity_registry = er.async_get(hass)

    entries = er.async_entries_for_config_entry(
        entity_registry,
        config_entry_id,
    )

    return {
        entity_entry.unique_id: hass.states.get(entity_entry.entity_id)
        for entity_entry in entries
        if (
            config_subentry_id is None
            or getattr(entity_entry, "config_subentry_id", None)
            == config_subentry_id
        )
    }