"""Tests for AreaGuard monitoring area contexts."""

from types import SimpleNamespace

from custom_components.area_guard.const import (
    CONF_AREA_ID,
    CONF_AREA_OVERRIDES,
    CONF_BATTERY_WARNING,
    CONF_LEGACY_INSTANCE_ID,
)
from custom_components.area_guard.data.context import (
    create_area_context,
)


def make_entry(options=None):
    """Create a minimal main config entry."""

    return SimpleNamespace(
        data={},
        options=options or {},
    )


def make_subentry(
    subentry_id="subentry_1",
    title="AreaGuard – Wohnzimmer",
    data=None,
):
    """Create a minimal area subentry."""

    return SimpleNamespace(
        subentry_id=subentry_id,
        title=title,
        data=data or {},
    )


def test_context_preserves_legacy_instance_id() -> None:
    """Keep the original instance ID for migrated areas."""

    entry = make_entry({
        CONF_BATTERY_WARNING: 25,
    })

    subentry = make_subentry(
        data={
            CONF_AREA_ID: "living_room",
            CONF_LEGACY_INSTANCE_ID: "legacy_entry_123",
        },
    )

    context = create_area_context(entry, subentry)

    assert context.entry_id == "legacy_entry_123"
    assert context.subentry_id == "subentry_1"
    assert context.title == "AreaGuard – Wohnzimmer"

    assert context.data[CONF_BATTERY_WARNING] == 25
    assert context.data[CONF_AREA_ID] == "living_room"
    assert context.data["name"] == "AreaGuard – Wohnzimmer"
    assert context.options == {}


def test_context_uses_subentry_id_for_new_areas() -> None:
    """Use the subentry ID when no legacy ID exists."""

    entry = make_entry({
        CONF_BATTERY_WARNING: 30,
    })

    subentry = make_subentry(
        subentry_id="new_area_456",
        title="AreaGuard – Schlafzimmer",
        data={
            CONF_AREA_ID: "bedroom",
        },
    )

    context = create_area_context(entry, subentry)

    assert context.entry_id == "new_area_456"
    assert context.subentry_id == "new_area_456"
    assert context.data[CONF_BATTERY_WARNING] == 30


def test_context_applies_area_specific_overrides() -> None:
    """Resolve individual area settings in the runtime context."""

    entry = make_entry({
        CONF_BATTERY_WARNING: 25,
    })

    subentry = make_subentry(
        data={
            CONF_AREA_ID: "living_room",
            CONF_AREA_OVERRIDES: {
                CONF_BATTERY_WARNING: 35,
            },
        },
    )

    context = create_area_context(entry, subentry)

    assert context.data[CONF_BATTERY_WARNING] == 35
    assert entry.options[CONF_BATTERY_WARNING] == 25