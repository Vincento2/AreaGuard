"""Tests for context-based notification configuration."""

from types import MappingProxyType, SimpleNamespace

import custom_components.area_guard.notifications as notification_module
from custom_components.area_guard.const import (
    CONF_MONITOR_AVAILABILITY,
)
from custom_components.area_guard.data.context import AreaGuardAreaContext
from custom_components.area_guard.notifications import (
    async_setup_notifications,
)


async def test_notifications_use_area_context_and_legacy_storage_id(
    hass,
    area_guard_entry,
    monkeypatch,
):
    """Use area settings while preserving the previous storage identifier."""

    created_stores = []

    class FakeStore:
        """In-memory replacement for Home Assistant Store."""

        def __init__(self, hass, version, key):
            self.key = key
            self.saved_data = None
            created_stores.append(self)

        async def async_load(self):
            return None

        async def async_save(self, data):
            self.saved_data = data

    monkeypatch.setattr(
        notification_module,
        "Store",
        FakeStore,
    )

    context = AreaGuardAreaContext(
        entry_id="legacy_instance_123",
        subentry_id="area_subentry_1",
        title="Wohnzimmer",
        data=MappingProxyType({
            CONF_MONITOR_AVAILABILITY: False,
        }),
        options=MappingProxyType({}),
    )

    coordinator_data = {
        "battery_details": [
            {
                "entity_id": "sensor.test_battery",
                "device_id": "device_1",
                "name": "Testgerät",
                "status": "unavailable",
            },
        ],
        "battery_entities": {
            "sensor.test_battery",
        },
        "monitored_device_ids": {
            "device_1",
        },
        "offline_devices": {
            "device_1",
        },
        "offline_battery_entities": {
            "sensor.test_battery",
        },
        "device_recovery_ready": {},
    }

    class FakeCoordinator:
        """Minimal coordinator for notification setup."""

        data = coordinator_data

        def async_add_listener(self, listener):
            self.listener = listener
            return lambda: None

    coordinator = FakeCoordinator()

    unsubscribe = await async_setup_notifications(
        hass,
        area_guard_entry,
        coordinator,
        context=context,
    )

    try:
        assert len(created_stores) == 1

        store = created_stores[0]

        assert store.key == (
            "area_guard_legacy_instance_123_notifications"
        )

        # Availability monitoring is disabled in this area context.
        # Therefore the currently unavailable device must not be stored
        # as an active offline notification.
        assert store.saved_data == {
            "active_statuses": {},
        }

    finally:
        unsubscribe()