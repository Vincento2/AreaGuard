
"""Tests for the AreaGuard state subscription manager."""

import pytest

from custom_components.area_guard.data import StateSubscriptionManager


async def test_subscriber_receives_only_requested_entity_changes(
    hass,
) -> None:
    """Only notify subscribers about their requested entities."""

    manager = StateSubscriptionManager(hass)
    await manager.async_setup()

    received = []

    manager.subscribe(
        {"sensor.tracked"},
        received.append,
    )

    hass.states.async_set("sensor.tracked", "50")
    hass.states.async_set("sensor.untracked", "20")

    await hass.async_block_till_done()

    assert len(received) == 1
    assert received[0].data["entity_id"] == "sensor.tracked"

    await manager.async_unload()


async def test_multiple_subscribers_share_entity_subscription(
    hass,
) -> None:
    """Forward one entity change to all subscribers."""

    manager = StateSubscriptionManager(hass)
    await manager.async_setup()

    first_received = []
    second_received = []

    unsubscribe_first = manager.subscribe(
        {"sensor.shared"},
        first_received.append,
    )

    unsubscribe_second = manager.subscribe(
        {"sensor.shared"},
        second_received.append,
    )

    assert manager._tracked_entity_ids == frozenset({
        "sensor.shared",
    })

    hass.states.async_set("sensor.shared", "10")
    await hass.async_block_till_done()

    assert len(first_received) == 1
    assert len(second_received) == 1

    # Removing the first subscriber must not affect the second one.
    unsubscribe_first()

    hass.states.async_set("sensor.shared", "20")
    await hass.async_block_till_done()

    assert len(first_received) == 1
    assert len(second_received) == 2

    unsubscribe_second()

    assert manager._tracked_entity_ids == frozenset()

    await manager.async_unload()


async def test_subscription_tracks_multiple_entities(
    hass,
) -> None:
    """Allow one subscriber to monitor multiple entities."""

    manager = StateSubscriptionManager(hass)
    await manager.async_setup()

    received_entity_ids = []

    manager.subscribe(
        {
            "sensor.first",
            "sensor.second",
        },
        lambda event: received_entity_ids.append(
            event.data["entity_id"]
        ),
    )

    hass.states.async_set("sensor.first", "1")
    hass.states.async_set("sensor.second", "2")
    hass.states.async_set("sensor.untracked", "3")

    await hass.async_block_till_done()

    assert set(received_entity_ids) == {
        "sensor.first",
        "sensor.second",
    }

    assert len(received_entity_ids) == 2

    await manager.async_unload()


async def test_async_listener_and_listener_error_isolation(
    hass,
) -> None:
    """Support asynchronous listeners and isolate callback failures."""

    manager = StateSubscriptionManager(hass)
    await manager.async_setup()

    received = []

    def failing_listener(event) -> None:
        """Simulate a listener failure."""
        raise RuntimeError("Simulated listener error")

    async def async_listener(event) -> None:
        """Receive a state change asynchronously."""
        received.append(event.data["entity_id"])

    manager.subscribe(
        {"sensor.shared"},
        failing_listener,
    )

    manager.subscribe(
        {"sensor.shared"},
        async_listener,
    )

    hass.states.async_set("sensor.shared", "10")

    await hass.async_block_till_done()

    assert received == ["sensor.shared"]

    await manager.async_unload()


async def test_unload_removes_all_subscriptions(
    hass,
) -> None:
    """Remove all subscriptions during unload."""

    manager = StateSubscriptionManager(hass)
    await manager.async_setup()

    received = []

    manager.subscribe(
        {"sensor.tracked"},
        received.append,
    )

    await manager.async_unload()

    assert manager._subscribers == {}
    assert manager._tracked_entity_ids == frozenset()
    assert manager._unsub_state_listener is None

    with pytest.raises(RuntimeError, match="has not been set up"):
        manager.subscribe(
            {"sensor.tracked"},
            received.append,
        )

    # Setup must be possible again after unloading.
    await manager.async_setup()

    manager.subscribe(
        {"sensor.tracked"},
        received.append,
    )

    hass.states.async_set("sensor.tracked", "10")
    await hass.async_block_till_done()

    assert len(received) == 1

    await manager.async_unload()
