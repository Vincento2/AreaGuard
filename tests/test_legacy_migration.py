"""Tests for preparing legacy AreaGuard migration plans."""

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from custom_components.area_guard.const import (
    CONF_AREA_NOTIFICATIONS,
    CONF_AREA_OVERRIDES,
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_ENABLED_MODULES,
    CONF_IS_CENTRAL,
    CONF_LEGACY_INSTANCE_ID,
    CONF_MODULE_OVERRIDES,
    CONF_NOTIFICATION_MODE,
    CONF_NOTIFICATION_SERVICE,
    CONF_NOTIFICATIONS_ENABLED,
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    NOTIFICATION_MODE_GLOBAL,
    NOTIFICATION_MODE_PER_AREA,
)

from custom_components.area_guard.data.migration import (
    build_legacy_migration_plan,
)


def make_entry(
    entry_id: str,
    title: str,
    created_at: datetime,
    data: dict | None = None,
    options: dict | None = None,
):
    """Create a minimal legacy config entry."""

    return SimpleNamespace(
        entry_id=entry_id,
        title=title,
        created_at=created_at,
        data=data or {},
        options=options or {},
    )


def make_timestamp(day: int) -> datetime:
    """Return a stable test timestamp."""

    return datetime(
        2026,
        12,
        day,
        tzinfo=timezone.utc,
    )


def test_oldest_entry_provides_global_threshold_baseline() -> None:
    """Keep different legacy thresholds as individual overrides."""

    oldest = make_entry(
        "legacy_first",
        "AreaGuard Living Room",
        make_timestamp(1),
        {
            "area_id": "living_room",
            CONF_IS_CENTRAL: False,
            CONF_BATTERY_WARNING: 25,
            CONF_BATTERY_CRITICAL: 10,
        },
    )

    newer = make_entry(
        "legacy_second",
        "AreaGuard Bedroom",
        make_timestamp(2),
        {
            "area_id": "bedroom",
            CONF_IS_CENTRAL: False,
            CONF_BATTERY_WARNING: 35,
            CONF_BATTERY_CRITICAL: 20,
        },
    )

    plan = build_legacy_migration_plan([
        newer,
        oldest,
    ])

    assert plan.global_options[CONF_BATTERY_WARNING] == 25
    assert plan.global_options[CONF_BATTERY_CRITICAL] == 10

    subentries = {
        item["data"][CONF_LEGACY_INSTANCE_ID]: item["data"]
        for item in plan.subentries
    }

    assert CONF_AREA_OVERRIDES not in subentries["legacy_first"]

    assert subentries["legacy_second"][CONF_AREA_OVERRIDES] == {
        CONF_BATTERY_WARNING: 35,
        CONF_BATTERY_CRITICAL: 20,
    }


def test_identical_notifications_become_global_settings() -> None:
    """Use one global profile when every legacy entry had identical settings."""

    first = make_entry(
        "legacy_first",
        "AreaGuard Living Room",
        make_timestamp(1),
        {
            CONF_IS_CENTRAL: False,
            CONF_NOTIFICATIONS_ENABLED: True,
            CONF_NOTIFICATION_SERVICE: "notify.mobile_app",
        },
    )

    second = make_entry(
        "legacy_second",
        "AreaGuard Bedroom",
        make_timestamp(2),
        {
            CONF_IS_CENTRAL: False,
            CONF_NOTIFICATIONS_ENABLED: True,
            CONF_NOTIFICATION_SERVICE: "notify.mobile_app",
        },
    )

    plan = build_legacy_migration_plan([first, second])

    assert (
        plan.global_options[CONF_NOTIFICATION_MODE]
        == NOTIFICATION_MODE_GLOBAL
    )

    assert plan.global_options[CONF_NOTIFICATIONS_ENABLED] is True

    assert (
        plan.global_options[CONF_NOTIFICATION_SERVICE]
        == "notify.mobile_app"
    )

    assert all(
        CONF_AREA_NOTIFICATIONS not in item["data"]
        for item in plan.subentries
    )


def test_different_notifications_remain_area_specific() -> None:
    """Preserve individual notification profiles when legacy entries differ."""

    first = make_entry(
        "legacy_first",
        "AreaGuard Living Room",
        make_timestamp(1),
        {
            CONF_IS_CENTRAL: False,
            CONF_NOTIFICATIONS_ENABLED: True,
            CONF_NOTIFICATION_SERVICE: "notify.mobile_app",
        },
    )

    second = make_entry(
        "legacy_second",
        "AreaGuard Bedroom",
        make_timestamp(2),
        {
            CONF_IS_CENTRAL: False,
            CONF_NOTIFICATIONS_ENABLED: True,
            CONF_NOTIFICATION_SERVICE: "notify.other",
        },
    )

    plan = build_legacy_migration_plan([first, second])

    assert (
        plan.global_options[CONF_NOTIFICATION_MODE]
        == NOTIFICATION_MODE_PER_AREA
    )

    profiles = {
        item["data"][CONF_LEGACY_INSTANCE_ID]:
            item["data"][CONF_AREA_NOTIFICATIONS]
        for item in plan.subentries
    }

    assert (
        profiles["legacy_first"][CONF_NOTIFICATION_SERVICE]
        == "notify.mobile_app"
    )

    assert (
        profiles["legacy_second"][CONF_NOTIFICATION_SERVICE]
        == "notify.other"
    )


def test_module_union_preserves_area_specific_disabling() -> None:
    """Merge globally enabled modules while retaining local exclusions."""

    first = make_entry(
        "legacy_first",
        "AreaGuard Living Room",
        make_timestamp(1),
        {
            CONF_IS_CENTRAL: False,
            CONF_ENABLED_MODULES: ["battery"],
        },
    )

    second = make_entry(
        "legacy_second",
        "AreaGuard Bedroom",
        make_timestamp(2),
        {
            CONF_IS_CENTRAL: False,
            CONF_ENABLED_MODULES: ["battery", "connectivity"],
        },
    )

    plan = build_legacy_migration_plan([first, second])

    assert plan.global_options[CONF_ENABLED_MODULES] == [
        "battery",
        "connectivity",
    ]

    subentries = {
        item["data"][CONF_LEGACY_INSTANCE_ID]: item["data"]
        for item in plan.subentries
    }

    assert subentries["legacy_first"][CONF_MODULE_OVERRIDES] == {
        "connectivity": False,
    }

    assert CONF_MODULE_OVERRIDES not in subentries["legacy_second"]


def test_central_entry_keeps_its_identity() -> None:
    """Preserve Central monitoring as a distinct monitoring subentry."""

    central = make_entry(
        "legacy_central",
        "AreaGuard Central",
        make_timestamp(1),
        {
            CONF_IS_CENTRAL: True,
        },
    )

    plan = build_legacy_migration_plan([central])

    assert len(plan.subentries) == 1

    subentry = plan.subentries[0]

    assert subentry["subentry_type"] == "area"
    assert subentry["unique_id"] == "legacy_central"

    assert (
        subentry["data"][CONF_LEGACY_INSTANCE_ID]
        == "legacy_central"
    )

    assert subentry["data"][CONF_IS_CENTRAL] is True


def test_empty_legacy_entry_list_is_rejected() -> None:
    """Require at least one legacy entry for a migration plan."""

    with pytest.raises(
        ValueError,
        match="At least one legacy",
    ):
        build_legacy_migration_plan([])


def test_explicitly_disabled_modules_remain_disabled() -> None:
    """Do not enable modules that were explicitly disabled everywhere."""

    entry = make_entry(
        "legacy_disabled",
        "AreaGuard Living Room",
        make_timestamp(1),
        {
            CONF_IS_CENTRAL: False,
            CONF_ENABLED_MODULES: [],
        },
    )

    plan = build_legacy_migration_plan([entry])

    assert plan.global_options[CONF_ENABLED_MODULES] == []