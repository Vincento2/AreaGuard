"""Tests for the AreaGuard battery monitoring module."""

from collections.abc import Callable
from typing import Any

import pytest

from homeassistant.core import HomeAssistant

import custom_components.area_guard.modules.base as base_module
from custom_components.area_guard.const import (
    CONF_AREA_ID,
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_IS_CENTRAL,
)
from custom_components.area_guard.data.models import (
    AreaRecord,
    DeviceRecord,
    EntityRecord,
)
from custom_components.area_guard.modules.battery import (
    BatteryMonitoringModule,
)


class FakeInventory:
    """Minimal inventory implementation for battery module tests."""

    def __init__(
        self,
        entities: tuple[EntityRecord, ...] = (),
        devices: tuple[DeviceRecord, ...] = (),
        areas: tuple[AreaRecord, ...] = (),
    ) -> None:
        """Initialize the fake inventory."""
        self.entities = tuple(entities)

        self._devices = {
            device.device_id: device
            for device in devices
        }

        self._areas = {
            area.area_id: area
            for area in areas
        }

    def get_device(self, device_id: str) -> DeviceRecord | None:
        """Return a device by ID."""
        return self._devices.get(device_id)

    def get_area(self, area_id: str) -> AreaRecord | None:
        """Return an area by ID."""
        return self._areas.get(area_id)

    def get_entities_for_device(
        self,
        device_id: str,
    ) -> tuple[EntityRecord, ...]:
        """Return all entities belonging to a device."""
        return tuple(
            entity
            for entity in self.entities
            if entity.device_id == device_id
        )


class FakeDataManager:
    """Minimal shared data manager for battery module tests."""

    def __init__(
        self,
        hass: HomeAssistant,
        inventory: FakeInventory,
    ) -> None:
        """Initialize the fake data manager."""
        self.hass = hass
        self.inventory = inventory

        self._inventory_listeners: dict[
            object,
            Callable[[FakeInventory], None],
        ] = {}

        self._state_subscriptions: dict[
            object,
            tuple[frozenset[str], Callable],
        ] = {}

    def get_state(self, entity_id: str):
        """Return the current Home Assistant state."""
        return self.hass.states.get(entity_id)

    def async_add_inventory_listener(
        self,
        listener: Callable[[FakeInventory], None],
    ) -> Callable[[], None]:
        """Register an inventory listener."""
        listener_id = object()
        self._inventory_listeners[listener_id] = listener

        def unsubscribe() -> None:
            """Remove the inventory listener."""
            self._inventory_listeners.pop(listener_id, None)

        return unsubscribe

    def subscribe_state_changes(
        self,
        entity_ids,
        listener: Callable,
    ) -> Callable[[], None]:
        """Register a state change subscription."""
        entity_id_set = frozenset(entity_ids)

        subscription_id = object()

        self._state_subscriptions[subscription_id] = (
            entity_id_set,
            listener,
        )

        def unsubscribe() -> None:
            """Remove the state subscription."""
            self._state_subscriptions.pop(subscription_id, None)

        return unsubscribe

    def set_state(
        self,
        entity_id: str,
        state: str,
        attributes: dict[str, Any] | None = None,
    ) -> None:
        """Update a state and notify matching subscribers."""
        self.hass.states.async_set(
            entity_id,
            state,
            attributes=attributes or {},
        )

        for entity_ids, listener in tuple(
            self._state_subscriptions.values()
        ):
            if entity_id in entity_ids:
                listener(None)

    def update_inventory(self, inventory: FakeInventory) -> None:
        """Replace the inventory and notify its subscribers."""
        self.inventory = inventory

        for listener in tuple(self._inventory_listeners.values()):
            listener(inventory)

    @property
    def active_inventory_listener_count(self) -> int:
        """Return the number of registered inventory listeners."""
        return len(self._inventory_listeners)

    @property
    def active_state_subscription_count(self) -> int:
        """Return the number of active state subscriptions."""
        return len(self._state_subscriptions)

    @property
    def subscribed_entity_ids(self) -> frozenset[str]:
        """Return the union of all subscribed entity IDs."""
        return frozenset(
            entity_id
            for entity_ids, _listener in self._state_subscriptions.values()
            for entity_id in entity_ids
        )


def create_entity(
    entity_id: str,
    *,
    device_id: str | None = None,
    area_id: str | None = None,
    effective_area_id: str | None = None,
    domain: str = "sensor",
    platform: str = "test",
    original_device_class: str | None = "battery",
    disabled_by: str | None = None,
    name: str | None = None,
    original_name: str | None = None,
) -> EntityRecord:
    """Create a registry entity record for tests."""
    return EntityRecord(
        registry_id=f"registry_{entity_id}",
        entity_id=entity_id,
        unique_id=f"unique_{entity_id}",
        domain=domain,
        platform=platform,
        device_id=device_id,
        area_id=area_id,
        effective_area_id=effective_area_id,
        original_device_class=original_device_class,
        disabled_by=disabled_by,
        name=name,
        original_name=original_name,
    )


def create_device(
    device_id: str,
    *,
    area_id: str | None = None,
    effective_area_id: str | None = None,
    name: str | None = None,
    name_by_user: str | None = None,
) -> DeviceRecord:
    """Create a registry device record for tests."""
    return DeviceRecord(
        device_id=device_id,
        area_id=area_id,
        effective_area_id=effective_area_id,
        name=name,
        name_by_user=name_by_user,
    )


def create_inventory(
    entities: tuple[EntityRecord, ...] = (),
    devices: tuple[DeviceRecord, ...] = (),
    areas: tuple[AreaRecord, ...] = (),
) -> FakeInventory:
    """Create a fake inventory."""
    return FakeInventory(
        entities=entities,
        devices=devices,
        areas=areas,
    )


def create_module(
    hass: HomeAssistant,
    entry,
    monkeypatch,
    inventory: FakeInventory,
    settings: dict[str, Any] | None = None,
):
    """Create a battery module with a fake data manager."""
    effective_settings = {
        CONF_IS_CENTRAL: True,
        CONF_BATTERY_WARNING: 25,
        CONF_BATTERY_CRITICAL: 10,
    }

    if settings:
        effective_settings.update(settings)

    # Settings are now resolved by MonitoringModule in base.py.
    monkeypatch.setattr(
        base_module,
        "get_entry_settings",
        lambda _entry: effective_settings,
    )

    data_manager = FakeDataManager(hass, inventory)

    module = BatteryMonitoringModule(
        hass,
        entry,
        data_manager,
    )

    return module, data_manager


async def test_battery_module_calculates_battery_thresholds(
    hass,
    area_guard_entry,
    monkeypatch,
) -> None:
    """Calculate battery counts and statuses correctly."""

    entities = (
        create_entity(
            "sensor.battery_critical",
            device_id="device_critical",
        ),
        create_entity(
            "sensor.battery_warning",
            device_id="device_warning",
        ),
        create_entity(
            "sensor.battery_normal",
            device_id="device_normal",
        ),
        create_entity(
            "sensor.battery_offline",
            device_id="device_offline",
        ),
        create_entity(
            "sensor.battery_unknown",
            device_id="device_unknown",
        ),
    )

    devices = (
        create_device(
            "device_critical",
            name="Critical Device",
            name_by_user="Critical User Name",
        ),
        create_device(
            "device_warning",
            name="Warning Device",
        ),
        create_device(
            "device_normal",
            name="Normal Device",
        ),
        create_device(
            "device_offline",
            name="Offline Device",
        ),
        create_device(
            "device_unknown",
            name="Unknown Device",
        ),
    )

    areas = (
        AreaRecord(
            area_id="living_room",
            name="Living Room",
        ),
    )

    inventory = create_inventory(
        entities=entities,
        devices=devices,
        areas=areas,
    )

    hass.states.async_set("sensor.battery_critical", "8")
    hass.states.async_set("sensor.battery_warning", "20")
    hass.states.async_set("sensor.battery_normal", "85")
    hass.states.async_set("sensor.battery_offline", "unavailable")
    hass.states.async_set("sensor.battery_unknown", "unknown")

    module, data_manager = create_module(
        hass,
        area_guard_entry,
        monkeypatch,
        inventory,
    )

    await module.async_setup()

    data = module.data

    assert data["battery_count"] == 5
    assert data["warning_count"] == 1
    assert data["critical_count"] == 1
    assert data["offline_battery_count"] == 1

    assert data["warning_entities"] == {
        "sensor.battery_warning",
    }

    assert data["critical_entities"] == {
        "sensor.battery_critical",
    }

    assert data["offline_battery_entities"] == {
        "sensor.battery_offline",
    }

    assert data["offline_devices"] == {
        "device_offline",
    }

    assert data["device_recovery_ready"]["device_offline"] is False
    assert data["device_recovery_ready"]["device_unknown"] is True

    details = {
        item["entity_id"]: item
        for item in data["battery_details"]
    }

    assert details["sensor.battery_critical"]["status"] == "critical"
    assert details["sensor.battery_critical"]["battery_level"] == 8
    assert details["sensor.battery_critical"]["name"] == "Critical User Name"

    assert details["sensor.battery_warning"]["status"] == "warning"
    assert details["sensor.battery_warning"]["battery_level"] == 20

    assert details["sensor.battery_normal"]["status"] == "ok"
    assert details["sensor.battery_normal"]["battery_level"] == 85

    assert details["sensor.battery_offline"]["status"] == "unavailable"
    assert details["sensor.battery_unknown"]["status"] == "unknown"

    assert data_manager.active_inventory_listener_count == 1
    assert data_manager.active_state_subscription_count == 1

    await module.async_unload()


async def test_battery_module_respects_room_scope_and_area_inheritance(
    hass,
    area_guard_entry,
    monkeypatch,
) -> None:
    """Monitor only batteries in the configured area."""

    entities = (
        create_entity(
            "sensor.direct_battery",
            area_id="room_a",
        ),
        create_entity(
            "sensor.inherited_battery",
            device_id="device_room_a",
        ),
        create_entity(
            "sensor.inherited_temperature",
            device_id="device_room_a",
            original_device_class="temperature",
        ),
        create_entity(
            "sensor.other_room_battery",
            area_id="room_b",
        ),
        create_entity(
            "sensor.mobile_battery",
            area_id="room_a",
            platform="mobile_app",
        ),
        create_entity(
            "binary_sensor.non_sensor_battery",
            area_id="room_a",
            domain="binary_sensor",
        ),
        create_entity(
            "sensor.disabled_battery",
            area_id="room_a",
            disabled_by="user",
        ),
    )

    devices = (
        create_device(
            "device_room_a",
            area_id="room_a",
            effective_area_id="room_a",
            name="Room A Device",
        ),
    )

    inventory = create_inventory(
        entities=entities,
        devices=devices,
    )

    hass.states.async_set("sensor.direct_battery", "80")
    hass.states.async_set("sensor.inherited_battery", "70")
    hass.states.async_set("sensor.inherited_temperature", "21")
    hass.states.async_set("sensor.other_room_battery", "30")
    hass.states.async_set("sensor.mobile_battery", "40")
    hass.states.async_set("binary_sensor.non_sensor_battery", "on")
    hass.states.async_set("sensor.disabled_battery", "50")

    module, data_manager = create_module(
        hass,
        area_guard_entry,
        monkeypatch,
        inventory,
        settings={
            CONF_IS_CENTRAL: False,
            CONF_AREA_ID: "room_a",
        },
    )

    await module.async_setup()

    assert module.data["battery_entities"] == {
        "sensor.direct_battery",
        "sensor.inherited_battery",
    }

    assert module.data["battery_count"] == 2

    # The battery and its enabled sibling entity are subscribed.
    assert data_manager.subscribed_entity_ids == {
        "sensor.direct_battery",
        "sensor.inherited_battery",
        "sensor.inherited_temperature",
    }

    await module.async_unload()


async def test_battery_module_central_scope_includes_all_areas(
    hass,
    area_guard_entry,
    monkeypatch,
) -> None:
    """Central monitoring includes batteries across all areas."""

    entities = (
        create_entity(
            "sensor.room_a_battery",
            area_id="room_a",
        ),
        create_entity(
            "sensor.room_b_battery",
            area_id="room_b",
        ),
        create_entity(
            "sensor.no_area_battery",
        ),
        create_entity(
            "sensor.mobile_battery",
            platform="mobile_app",
        ),
        create_entity(
            "sensor.disabled_battery",
            disabled_by="user",
        ),
    )

    inventory = create_inventory(entities=entities)

    hass.states.async_set("sensor.room_a_battery", "80")
    hass.states.async_set("sensor.room_b_battery", "60")
    hass.states.async_set("sensor.no_area_battery", "90")
    hass.states.async_set("sensor.mobile_battery", "50")
    hass.states.async_set("sensor.disabled_battery", "40")

    module, _data_manager = create_module(
        hass,
        area_guard_entry,
        monkeypatch,
        inventory,
        settings={
            CONF_IS_CENTRAL: True,
        },
    )

    await module.async_setup()

    assert module.data["battery_entities"] == {
        "sensor.room_a_battery",
        "sensor.room_b_battery",
        "sensor.no_area_battery",
    }

    assert module.data["battery_count"] == 3

    await module.async_unload()


async def test_battery_module_detects_device_offline_and_recovery(
    hass,
    area_guard_entry,
    monkeypatch,
) -> None:
    """Detect fully unavailable devices and recovery readiness."""

    entities = (
        create_entity(
            "sensor.offline_battery",
            device_id="device_offline",
        ),
        create_entity(
            "sensor.offline_temperature",
            device_id="device_offline",
            original_device_class="temperature",
        ),
        create_entity(
            "sensor.recovery_battery",
            device_id="device_recovery",
        ),
        create_entity(
            "sensor.recovery_temperature",
            device_id="device_recovery",
            original_device_class="temperature",
        ),
        create_entity(
            "sensor.standalone_battery",
        ),
    )

    devices = (
        create_device("device_offline", name="Offline Device"),
        create_device("device_recovery", name="Recovery Device"),
    )

    inventory = create_inventory(
        entities=entities,
        devices=devices,
    )

    hass.states.async_set(
        "sensor.offline_battery",
        "unavailable",
    )
    hass.states.async_set(
        "sensor.offline_temperature",
        "unavailable",
    )

    hass.states.async_set(
        "sensor.recovery_battery",
        "unavailable",
    )
    hass.states.async_set(
        "sensor.recovery_temperature",
        "unknown",
    )

    hass.states.async_set(
        "sensor.standalone_battery",
        "unavailable",
    )

    module, _data_manager = create_module(
        hass,
        area_guard_entry,
        monkeypatch,
        inventory,
    )

    await module.async_setup()

    data = module.data

    assert data["offline_devices"] == {
        "device_offline",
        "sensor.standalone_battery",
    }

    assert data["offline_device_count"] == 2

    assert data["offline_battery_entities"] == {
        "sensor.offline_battery",
        "sensor.recovery_battery",
        "sensor.standalone_battery",
    }

    assert data["device_recovery_ready"] == {
        "device_offline": False,
        "device_recovery": True,
    }

    assert data["monitored_device_ids"] == {
        "device_offline",
        "device_recovery",
    }

    await module.async_unload()


async def test_battery_module_detects_live_battery_device_class(
    hass,
    area_guard_entry,
    monkeypatch,
) -> None:
    """Recognize batteries from live states when registry class is absent."""

    entity = create_entity(
        "sensor.dynamic_battery",
        original_device_class=None,
    )

    inventory = create_inventory(entities=(entity,))

    hass.states.async_set(
        "sensor.dynamic_battery",
        "15",
        attributes={
            "device_class": "battery",
            "unit_of_measurement": "%",
        },
    )

    module, _data_manager = create_module(
        hass,
        area_guard_entry,
        monkeypatch,
        inventory,
    )

    await module.async_setup()

    assert module.data["battery_count"] == 1
    assert module.data["warning_count"] == 1
    assert module.data["critical_count"] == 0

    await module.async_unload()


async def test_battery_module_updates_data_on_state_changes(
    hass,
    area_guard_entry,
    monkeypatch,
) -> None:
    """Recalculate battery data and notify listeners on state changes."""

    entity = create_entity("sensor.changing_battery")

    inventory = create_inventory(entities=(entity,))

    hass.states.async_set("sensor.changing_battery", "80")

    module, data_manager = create_module(
        hass,
        area_guard_entry,
        monkeypatch,
        inventory,
    )

    await module.async_setup()

    received_updates = []

    module.add_listener(received_updates.append)

    assert module.data["battery_count"] == 1
    assert module.data["warning_count"] == 0
    assert module.data["critical_count"] == 0

    data_manager.set_state(
        "sensor.changing_battery",
        "20",
    )

    assert module.data["warning_count"] == 1
    assert module.data["critical_count"] == 0
    assert len(received_updates) == 1
    assert received_updates[0]["warning_entities"] == {
        "sensor.changing_battery",
    }

    data_manager.set_state(
        "sensor.changing_battery",
        "8",
    )

    assert module.data["warning_count"] == 0
    assert module.data["critical_count"] == 1
    assert len(received_updates) == 2

    data_manager.set_state(
        "sensor.changing_battery",
        "80",
    )

    assert module.data["warning_count"] == 0
    assert module.data["critical_count"] == 0
    assert len(received_updates) == 3

    await module.async_unload()


async def test_battery_module_refreshes_after_inventory_changes(
    hass,
    area_guard_entry,
    monkeypatch,
) -> None:
    """Refresh battery caches and subscriptions after inventory changes."""

    first_entity = create_entity("sensor.first_battery")
    second_entity = create_entity("sensor.second_battery")

    initial_inventory = create_inventory(
        entities=(first_entity,),
    )

    hass.states.async_set("sensor.first_battery", "80")
    hass.states.async_set("sensor.second_battery", "8")

    module, data_manager = create_module(
        hass,
        area_guard_entry,
        monkeypatch,
        initial_inventory,
    )

    await module.async_setup()

    assert module.data["battery_count"] == 1
    assert data_manager.subscribed_entity_ids == {
        "sensor.first_battery",
    }

    updated_inventory = create_inventory(
        entities=(
            first_entity,
            second_entity,
        ),
    )

    data_manager.update_inventory(updated_inventory)

    assert module.data["battery_count"] == 2
    assert module.data["critical_count"] == 1

    assert data_manager.active_state_subscription_count == 1

    assert data_manager.subscribed_entity_ids == {
        "sensor.first_battery",
        "sensor.second_battery",
    }

    # Removing the second battery must also remove its state subscription.
    reduced_inventory = create_inventory(
        entities=(first_entity,),
    )

    data_manager.update_inventory(reduced_inventory)

    assert module.data["battery_count"] == 1
    assert module.data["critical_count"] == 0

    assert data_manager.active_state_subscription_count == 1

    assert data_manager.subscribed_entity_ids == {
        "sensor.first_battery",
    }

    await module.async_unload()


async def test_battery_module_unload_releases_subscriptions_and_can_restart(
    hass,
    area_guard_entry,
    monkeypatch,
) -> None:
    """Release subscriptions during unload and support reinitialization."""

    entity = create_entity("sensor.restart_battery")
    inventory = create_inventory(entities=(entity,))

    hass.states.async_set("sensor.restart_battery", "80")

    module, data_manager = create_module(
        hass,
        area_guard_entry,
        monkeypatch,
        inventory,
    )

    await module.async_setup()

    assert data_manager.active_inventory_listener_count == 1
    assert data_manager.active_state_subscription_count == 1

    await module.async_unload()

    assert data_manager.active_inventory_listener_count == 0
    assert data_manager.active_state_subscription_count == 0

    with pytest.raises(
        RuntimeError,
        match="has not been set up",
    ):
        _ = module.data

    # Unloading twice must be safe.
    assert await module.async_unload() is True

    await module.async_setup()

    assert module.data["battery_count"] == 1
    assert data_manager.active_inventory_listener_count == 1
    assert data_manager.active_state_subscription_count == 1

    await module.async_unload()

    assert data_manager.active_inventory_listener_count == 0
    assert data_manager.active_state_subscription_count == 0