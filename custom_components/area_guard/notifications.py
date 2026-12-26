
"""AreaGuard notification handling."""

from homeassistant.core import HomeAssistant, Event
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store

from .const import (
    DOMAIN,
    CONF_NOTIFICATIONS_ENABLED,
    CONF_NOTIFICATION_SERVICE,
    CONF_NOTIFY_BATTERY_WARNING,
    CONF_NOTIFY_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_BATTERY_CRITICAL,
    DEFAULT_NOTIFICATIONS_ENABLED,
    DEFAULT_NOTIFY_BATTERY_WARNING,
    DEFAULT_NOTIFY_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    DEFAULT_BATTERY_CRITICAL,
)
from .helpers import get_entry_settings
from .battery import (
    get_area_sensor_entities,
    get_battery_entities,
)


async def async_setup_notifications(hass: HomeAssistant, entry):
    """Set up persistent battery notifications."""

    store = Store(
        hass,
        1,
        f"{DOMAIN}_{entry.entry_id}_notifications",
    )

    stored_data = await store.async_load() or {}

    # Load existing states and migrate the previous storage format.
    active_statuses = dict(
        stored_data.get("active_statuses", {})
    )

    for entity_id in stored_data.get("active_warnings", []):
        active_statuses.setdefault(entity_id, "warning")

    async def save_state():
        """Persist active notification states."""

        await store.async_save({
            "active_statuses": active_statuses,
        })

    def get_battery_status(entity_id):
        """Determine the current battery status."""

        state = hass.states.get(entity_id)

        if state is None:
            return None

        try:
            level = float(state.state)
        except (TypeError, ValueError):
            return None

        settings = get_entry_settings(entry)

        warning_threshold = settings.get(
            CONF_BATTERY_WARNING,
            DEFAULT_BATTERY_WARNING,
        )

        critical_threshold = settings.get(
            CONF_BATTERY_CRITICAL,
            DEFAULT_BATTERY_CRITICAL,
        )

        if level <= critical_threshold:
            return "critical"

        if level <= warning_threshold:
            return "warning"

        return None

    async def send_notification(entity_id, status):
        """Send a battery notification."""

        settings = get_entry_settings(entry)

        if not settings.get(
            CONF_NOTIFICATIONS_ENABLED,
            DEFAULT_NOTIFICATIONS_ENABLED,
        ):
            return

        if status == "warning":
            enabled = settings.get(
                CONF_NOTIFY_BATTERY_WARNING,
                DEFAULT_NOTIFY_BATTERY_WARNING,
            )
            title = "AreaGuard – Batteriewarnung"
            message_prefix = "hat einen niedrigen Batteriestand von"

        elif status == "critical":
            enabled = settings.get(
                CONF_NOTIFY_BATTERY_CRITICAL,
                DEFAULT_NOTIFY_BATTERY_CRITICAL,
            )
            title = "AreaGuard – Kritischer Batteriestand"
            message_prefix = "hat einen kritischen Batteriestand von"

        else:
            return

        if not enabled:
            return

        notification_service = settings.get(
            CONF_NOTIFICATION_SERVICE
        )

        if not notification_service:
            return

        state = hass.states.get(entity_id)

        if state is None:
            return

        name = state.attributes.get(
            "friendly_name",
            entity_id,
        )

        domain, service = notification_service.split(".", 1)

        await hass.services.async_call(
            domain,
            service,
            {
                "title": title,
                "message": (
                    f"{name} {message_prefix} "
                    f"{state.state} %."
                ),
            },
            blocking=True,
        )

    async def synchronize_startup():
        """Synchronize notification states without sending messages."""

        area_entities = await get_area_sensor_entities(
            hass,
            entry,
        )

        battery_entities = set(
            await get_battery_entities(hass, entry)
        )

        previous_statuses = dict(active_statuses)
        active_statuses.clear()

        for entity_id in battery_entities:
            state = hass.states.get(entity_id)

            if state is None:
                continue

            current_status = get_battery_status(entity_id)

            if current_status is not None:
                active_statuses[entity_id] = current_status

            elif state.state in ("unknown", "unavailable"):
                previous_status = previous_statuses.get(entity_id)

                if previous_status is not None:
                    active_statuses[entity_id] = previous_status

        await save_state()

        return area_entities

    monitored_entities = await synchronize_startup()

    async def async_state_changed(event: Event):
        """React to battery state changes."""

        entity_id = event.data.get("entity_id")

        battery_entities = await get_battery_entities(
            hass,
            entry,
        )

        if entity_id not in battery_entities:
            return

        current_status = get_battery_status(entity_id)
        previous_status = active_statuses.get(entity_id)

        # Ignore unknown or unavailable states.
        if current_status is None:
            state = hass.states.get(entity_id)

            if state is None or state.state in (
                "unknown",
                "unavailable",
            ):
                return

            # Battery has recovered.
            if previous_status is not None:
                active_statuses.pop(entity_id, None)
                await save_state()

            return

        # No change in notification status.
        if current_status == previous_status:
            return

        # Save before sending to prevent duplicate messages
        # after a restart.
        active_statuses[entity_id] = current_status
        await save_state()

        await send_notification(entity_id, current_status)

    unsub_state = async_track_state_change_event(
        hass,
        monitored_entities,
        async_state_changed,
    )

    async def async_registry_changed(event: Event):
        """Refresh monitored entities after registry changes."""

        nonlocal unsub_state, monitored_entities

        new_entities = await synchronize_startup()

        if new_entities == monitored_entities:
            return

        unsub_state()
        monitored_entities = new_entities

        unsub_state = async_track_state_change_event(
            hass,
            monitored_entities,
            async_state_changed,
        )

    unsub_entity_registry = hass.bus.async_listen(
        "entity_registry_updated",
        async_registry_changed,
    )

    unsub_device_registry = hass.bus.async_listen(
        "device_registry_updated",
        async_registry_changed,
    )

    def unsubscribe():
        """Stop notification listeners."""

        unsub_state()
        unsub_entity_registry()
        unsub_device_registry()

    return unsubscribe
