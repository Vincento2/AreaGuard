"""AreaGuard notification handling."""

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    DOMAIN,
    CONF_NOTIFICATIONS_ENABLED,
    CONF_NOTIFICATION_SERVICE,
    CONF_NOTIFY_BATTERY_WARNING,
    CONF_NOTIFY_BATTERY_CRITICAL,
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_RECOVERY,
    CONF_MONITOR_AVAILABILITY,
    DEFAULT_NOTIFICATIONS_ENABLED,
    DEFAULT_NOTIFY_BATTERY_WARNING,
    DEFAULT_NOTIFY_BATTERY_CRITICAL,
    DEFAULT_NOTIFY_OFFLINE,
    DEFAULT_NOTIFY_RECOVERY,
)
from .data.context import AreaGuardAreaContext
from .helpers import get_entry_settings
from .coordinator_adapter import AreaGuardCoordinatorAdapter
from .translation_helper import async_get_translation


_LOGGER = logging.getLogger(__name__)


async def async_setup_notifications(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: AreaGuardCoordinatorAdapter,
    context: AreaGuardAreaContext | None = None,
):
    """Set up persistent battery and availability notifications."""

    # Keep the previous storage identifier so existing notification
    # states survive the migration to config subentries.
    instance_id = (
        context.entry_id
        if context is not None
        else entry.entry_id
    )

    store = Store(
        hass,
        1,
        f"{DOMAIN}_{instance_id}_notifications",
    )

    stored_data = await store.async_load() or {}

    active_statuses = dict(
        stored_data.get("active_statuses", {})
    )

    # Migrate warning states saved by older AreaGuard versions.
    for entity_id in stored_data.get("active_warnings", []):
        active_statuses.setdefault(entity_id, "warning")

    processing_lock = asyncio.Lock()

    def get_settings():
        """Return the effective settings for this monitoring instance."""

        if context is not None:
            return context.data

        # Temporary compatibility for the previous ConfigEntry setup.
        return get_entry_settings(entry)

    def get_battery_details(data):
        """Return battery details indexed by entity ID."""

        return {
            battery["entity_id"]: battery
            for battery in data.get("battery_details", [])
        }

    def get_batteries_by_device(batteries_by_id):
        """Return one representative battery entry per device."""

        batteries_by_device = {}

        for battery in batteries_by_id.values():
            device_id = battery.get("device_id")

            if device_id is not None:
                batteries_by_device.setdefault(
                    device_id,
                    battery,
                )

        return batteries_by_device

    def get_offline_targets(
        data,
        batteries_by_id,
        batteries_by_device,
    ):
        """Build one offline target per device or standalone battery."""

        targets = {}

        for device_id in data.get("offline_devices", set()):
            # Standalone entities are handled separately below.
            if device_id not in data.get("monitored_device_ids", set()):
                continue

            battery = batteries_by_device.get(device_id)

            if battery is None:
                continue

            targets[f"device:{device_id}"] = {
                "name": battery["name"],
            }

        offline_batteries = data.get(
            "offline_battery_entities",
            set(),
        )

        for entity_id in offline_batteries:
            battery = batteries_by_id.get(entity_id)

            if battery is None or battery.get("device_id") is not None:
                continue

            targets[f"entity:{entity_id}"] = {
                "name": battery["name"],
            }

        return targets

    async def save_state():
        """Persist active notification states."""

        await store.async_save({
            "active_statuses": active_statuses,
        })

    async def send_notification(
        name: str,
        status: str,
        *,
        level: int | float | None = None,
        unit: str = "%",
    ) -> None:
        """Send a localized notification when the matching option is enabled."""

        settings = get_settings()

        if not settings.get(
            CONF_NOTIFICATIONS_ENABLED,
            DEFAULT_NOTIFICATIONS_ENABLED,
        ):
            return

        # Device availability notifications depend on availability monitoring.
        # Battery recovery notifications are intentionally independent of it.
        if status in ("offline", "recovery") and not settings.get(
            CONF_MONITOR_AVAILABILITY,
            True,
        ):
            return

        if status == "warning":
            enabled = settings.get(
                CONF_NOTIFY_BATTERY_WARNING,
                DEFAULT_NOTIFY_BATTERY_WARNING,
            )
            title_key = "notification_battery_warning_title"
            message_key = "notification_battery_warning_message"

        elif status == "critical":
            enabled = settings.get(
                CONF_NOTIFY_BATTERY_CRITICAL,
                DEFAULT_NOTIFY_BATTERY_CRITICAL,
            )
            title_key = "notification_battery_critical_title"
            message_key = "notification_battery_critical_message"

        elif status == "offline":
            enabled = settings.get(
                CONF_NOTIFY_OFFLINE,
                DEFAULT_NOTIFY_OFFLINE,
            )
            title_key = "notification_device_offline_title"
            message_key = "notification_device_offline_message"

        elif status == "recovery":
            enabled = settings.get(
                CONF_NOTIFY_RECOVERY,
                DEFAULT_NOTIFY_RECOVERY,
            )
            title_key = "notification_device_recovery_title"
            message_key = "notification_device_recovery_message"

        elif status == "battery_recovery":
            enabled = settings.get(
                CONF_NOTIFY_RECOVERY,
                DEFAULT_NOTIFY_RECOVERY,
            )
            title_key = "notification_battery_recovery_title"
            message_key = "notification_battery_recovery_message"

        else:
            return

        if not enabled:
            return

        notification_service = settings.get(
            CONF_NOTIFICATION_SERVICE
        )

        if (
            not isinstance(notification_service, str)
            or "." not in notification_service
        ):
            return

        domain, service = notification_service.split(".", 1)

        if not domain or not service:
            return

        placeholders = {
            "name": name,
            "level": level if level is not None else "?",
            "unit": unit or "%",
        }

        title = await async_get_translation(hass, title_key)
        message = await async_get_translation(
            hass,
            message_key,
            placeholders=placeholders,
        )

        await hass.services.async_call(
            domain,
            service,
            {
                "title": title,
                "message": message,
            },
            blocking=True,
        )

    async def synchronize_startup():
        """Synchronize saved states without sending startup notifications."""

        data = coordinator.data
        batteries_by_id = get_battery_details(data)
        batteries_by_device = get_batteries_by_device(batteries_by_id)

        monitored_batteries = data.get("battery_entities", set())
        monitored_devices = data.get("monitored_device_ids", set())
        device_recovery_ready = data.get("device_recovery_ready", {})

        settings = get_settings()
        monitor_availability = settings.get(
            CONF_MONITOR_AVAILABILITY,
            True,
        )

        offline_targets = (
            get_offline_targets(
                data,
                batteries_by_id,
                batteries_by_device,
            )
            if monitor_availability
            else {}
        )

        previous_statuses = dict(active_statuses)
        synchronized_statuses = {}

        # Keep warning states for entities whose integrations have not
        # published a usable value yet. This prevents duplicate alerts after
        # a Home Assistant restart.
        for entity_id in monitored_batteries:
            battery = batteries_by_id.get(entity_id)
            previous_status = previous_statuses.get(entity_id)

            current_status = (
                battery.get("status")
                if battery is not None
                else "unknown"
            )

            if current_status in ("warning", "critical"):
                synchronized_statuses[entity_id] = current_status

            elif (
                current_status in ("unknown", "unavailable")
                and previous_status in ("warning", "critical")
            ):
                synchronized_statuses[entity_id] = previous_status

        if monitor_availability:
            # Current offline conditions are initialized silently at startup.
            for target_key in offline_targets:
                synchronized_statuses[target_key] = "offline"

            # Preserve previously stored offline states while no entity has
            # yet provided a state other than unavailable.
            for target_key, previous_status in previous_statuses.items():
                if previous_status != "offline" or target_key in offline_targets:
                    continue

                if target_key.startswith("device:"):
                    device_id = target_key.removeprefix("device:")

                    if (
                        device_id in monitored_devices
                        and not device_recovery_ready.get(device_id, False)
                    ):
                        synchronized_statuses[target_key] = "offline"

                elif target_key.startswith("entity:"):
                    entity_id = target_key.removeprefix("entity:")
                    battery = batteries_by_id.get(entity_id)

                    if (
                        battery is not None
                        and battery.get("device_id") is None
                        and battery.get("status") in ("unknown", "unavailable")
                    ):
                        synchronized_statuses[target_key] = "offline"

        active_statuses.clear()
        active_statuses.update(synchronized_statuses)

        await save_state()

    async def process_status_changes():
        """Process coordinator data and send only actual status transitions."""

        async with processing_lock:
            data = coordinator.data
            batteries_by_id = get_battery_details(data)
            batteries_by_device = get_batteries_by_device(batteries_by_id)

            monitored_batteries = data.get("battery_entities", set())
            monitored_devices = data.get("monitored_device_ids", set())
            device_recovery_ready = data.get("device_recovery_ready", {})

            settings = get_settings()
            monitor_availability = settings.get(
                CONF_MONITOR_AVAILABILITY,
                True,
            )

            offline_targets = (
                get_offline_targets(
                    data,
                    batteries_by_id,
                    batteries_by_device,
                )
                if monitor_availability
                else {}
            )

            current_statuses = {}

            # Battery warnings and critical states come directly from the
            # coordinator's single calculation.
            for entity_id in monitored_batteries:
                battery = batteries_by_id.get(entity_id)

                if battery is None:
                    continue

                status = battery.get("status")

                if status in ("warning", "critical"):
                    current_statuses[entity_id] = status

            # Offline targets are already grouped by device by the coordinator.
            for target_key in offline_targets:
                current_statuses[target_key] = "offline"

            # Discard statuses whose entities/devices are no longer monitored.
            for key in list(active_statuses):
                if key.startswith("device:"):
                    device_id = key.removeprefix("device:")

                    if (
                        not monitor_availability
                        or device_id not in monitored_devices
                    ):
                        active_statuses.pop(key, None)

                elif key.startswith("entity:"):
                    entity_id = key.removeprefix("entity:")
                    battery = batteries_by_id.get(entity_id)

                    if (
                        not monitor_availability
                        or battery is None
                        or battery.get("device_id") is not None
                    ):
                        active_statuses.pop(key, None)

                elif key not in monitored_batteries:
                    active_statuses.pop(key, None)

            notifications_to_send = []

            # Detect recovery for previous states that are no longer active.
            for key, previous_status in list(active_statuses.items()):
                if key in current_statuses:
                    continue

                if key.startswith("device:"):
                    device_id = key.removeprefix("device:")

                    if device_recovery_ready.get(device_id, False):
                        active_statuses.pop(key, None)

                        battery = batteries_by_device.get(device_id)
                        name = (
                            battery["name"]
                            if battery is not None
                            else device_id
                        )

                        notifications_to_send.append((
                            key,
                            previous_status,
                            name,
                            "recovery",
                            None,
                            None,
                        ))

                    continue

                if key.startswith("entity:"):
                    entity_id = key.removeprefix("entity:")
                    battery = batteries_by_id.get(entity_id)

                    if battery is None:
                        active_statuses.pop(key, None)
                        continue

                    if battery.get("status") in ("ok", "warning", "critical"):
                        active_statuses.pop(key, None)
                        notifications_to_send.append((
                            key,
                            previous_status,
                            battery["name"],
                            "recovery",
                            None,
                            None,
                        ))

                    continue

                # A warning/critical battery status is retained while its
                # integration reports unknown/unavailable or has no state.
                battery = batteries_by_id.get(key)

                if battery is None:
                    active_statuses.pop(key, None)
                    continue

                if battery.get("status") == "ok":
                    active_statuses.pop(key, None)
                    notifications_to_send.append((
                        key,
                        previous_status,
                        battery["name"],
                        "battery_recovery",
                        battery.get("battery_level"),
                        battery.get("unit") or "%",
                    ))

            # Add new states and handle warning/critical severity changes.
            for key, current_status in current_statuses.items():
                previous_status = active_statuses.get(key)

                if previous_status == current_status:
                    continue

                active_statuses[key] = current_status

                if key.startswith("device:") or key.startswith("entity:"):
                    target = offline_targets[key]
                    name = target["name"]
                    level = None
                    unit = "%"

                else:
                    battery = batteries_by_id[key]
                    name = battery["name"]
                    level = battery.get("battery_level")
                    unit = battery.get("unit") or "%"

                notifications_to_send.append((
                    key,
                    previous_status,
                    name,
                    current_status,
                    level,
                    unit,
                ))

            # Only keep a transition as completed if notification delivery
            # succeeds. Failed deliveries are retried on a later update.
            for (
                key,
                previous_status,
                name,
                status,
                level,
                unit,
            ) in notifications_to_send:
                try:
                    await send_notification(
                        name,
                        status,
                        level=level,
                        unit=unit or "%",
                    )
                except Exception:
                    _LOGGER.exception(
                        "Failed to send %s notification for %s",
                        status,
                        name,
                    )

                    if previous_status is None:
                        active_statuses.pop(key, None)
                    else:
                        active_statuses[key] = previous_status

            await save_state()

    await synchronize_startup()

    def coordinator_updated():
        """Schedule notification processing after coordinator updates."""

        hass.async_create_task(process_status_changes())

    unsubscribe_coordinator = coordinator.async_add_listener(
        coordinator_updated
    )

    def unsubscribe():
        """Stop listening for coordinator updates."""

        unsubscribe_coordinator()

    return unsubscribe