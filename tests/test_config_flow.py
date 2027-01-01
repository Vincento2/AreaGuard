"""Tests for the AreaGuard main and subentry configuration flows."""

from homeassistant.config_entries import (
    FlowType,
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    SubentryFlowContext,
)
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar

from custom_components.area_guard.config_flow import (
    MAIN_CONFIG_UNIQUE_ID,
    AreaGuardConfigFlow,
    AreaGuardOptionsFlow,
)
from custom_components.area_guard.const import (
    CONF_AREA_ID,
    CONF_AREA_NOTIFICATIONS,
    CONF_IS_CENTRAL,
    CONF_LEGACY_INSTANCE_ID,
    CONF_MIGRATION_PENDING,
    CONF_NOTIFICATION_MODE,
    CONF_NOTIFICATION_SERVICE,
    CONF_NOTIFICATIONS_ENABLED,
    CONF_NOTIFY_BATTERY_CRITICAL,
    CONF_NOTIFY_BATTERY_WARNING,
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_RECOVERY,
    DOMAIN,
    NOTIFICATION_MODE_PER_AREA,
    SUBENTRY_TYPE_AREA,
)
from custom_components.area_guard.subentry_flow import (
    AreaGuardAreaSubentryFlow,
)


def test_area_subentry_flow_is_registered() -> None:
    """Register the area subentry flow with the main config flow."""

    supported_types = (
        AreaGuardConfigFlow.async_get_supported_subentry_types(None)
    )

    assert supported_types == {
        SUBENTRY_TYPE_AREA: AreaGuardAreaSubentryFlow,
    }


def test_global_options_flow_is_available() -> None:
    """Provide the global options flow."""

    options_flow = AreaGuardConfigFlow.async_get_options_flow(None)

    assert isinstance(
        options_flow,
        AreaGuardOptionsFlow,
    )


async def test_new_installation_starts_first_area_flow(hass) -> None:
    """Create the main entry and immediately start the area subentry flow."""

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": SOURCE_USER,
        },
    )

    # No empty confirmation form should be displayed.
    assert result["type"] is FlowResultType.CREATE_ENTRY

    entry = result["result"]

    assert entry.unique_id == MAIN_CONFIG_UNIQUE_ID
    assert entry.title == "AreaGuard"
    assert not entry.subentries

    # The first screen shown to the user must be the area subentry flow.
    assert result["next_flow"][0] is FlowType.CONFIG_SUBENTRIES_FLOW

    next_flow_id = result["next_flow"][1]

    subentry_result = await hass.config_entries.subentries.async_configure(
        next_flow_id,
        user_input=None,
    )

    assert subentry_result["type"] is FlowResultType.FORM
    assert subentry_result["step_id"] == "user"


async def test_existing_installation_creates_migration_plan(
    hass,
    legacy_area_guard_entry,
) -> None:
    """Migrate an existing installation into the new subentry structure."""

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": SOURCE_USER,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY

    entry = result["result"]

    assert entry.unique_id == MAIN_CONFIG_UNIQUE_ID
    assert entry.title == "AreaGuard"

    # Migration must be completed during setup.
    assert CONF_MIGRATION_PENDING not in entry.data

    # The legacy installation must become exactly one subentry.
    assert len(entry.subentries) == 1

    migrated_subentry = next(iter(entry.subentries.values()))

    assert migrated_subentry.subentry_type == SUBENTRY_TYPE_AREA
    assert migrated_subentry.unique_id == legacy_area_guard_entry.entry_id

    assert (
        migrated_subentry.data[CONF_LEGACY_INSTANCE_ID]
        == legacy_area_guard_entry.entry_id
    )

    # The old config entry must no longer exist.
    assert (
        hass.config_entries.async_get_entry(
            legacy_area_guard_entry.entry_id
        )
        is None
    )

    assert result.get("next_flow") is None


async def test_area_subentry_can_be_created(hass, area_guard_entry) -> None:
    """Create an area monitoring subentry through Home Assistant."""

    area = ar.async_get(hass).async_create("Wohnzimmer")

    flow = await hass.config_entries.subentries.async_init(
        (
            area_guard_entry.entry_id,
            SUBENTRY_TYPE_AREA,
        ),
        context=SubentryFlowContext(
            source=SOURCE_USER,
        ),
    )

    assert flow["type"] is FlowResultType.FORM
    assert flow["step_id"] == "user"

    result = await hass.config_entries.subentries.async_configure(
        flow["flow_id"],
        user_input={
            CONF_IS_CENTRAL: False,
            CONF_AREA_ID: area.id,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY

    created_subentries = [
        subentry
        for subentry in area_guard_entry.subentries.values()
        if subentry.unique_id == f"area:{area.id}"
    ]

    assert len(created_subentries) == 1

    subentry = created_subentries[0]

    assert subentry.subentry_type == SUBENTRY_TYPE_AREA
    assert subentry.data[CONF_IS_CENTRAL] is False
    assert subentry.data[CONF_AREA_ID] == area.id


async def test_duplicate_area_subentry_is_rejected(
    hass,
    area_guard_entry,
) -> None:
    """Prevent monitoring the same Home Assistant area twice."""

    area = ar.async_get(hass).async_create("Wohnzimmer")

    first_flow = await hass.config_entries.subentries.async_init(
        (
            area_guard_entry.entry_id,
            SUBENTRY_TYPE_AREA,
        ),
        context=SubentryFlowContext(
            source=SOURCE_USER,
        ),
    )

    first_result = await hass.config_entries.subentries.async_configure(
        first_flow["flow_id"],
        user_input={
            CONF_IS_CENTRAL: False,
            CONF_AREA_ID: area.id,
        },
    )

    assert first_result["type"] is FlowResultType.CREATE_ENTRY

    second_flow = await hass.config_entries.subentries.async_init(
        (
            area_guard_entry.entry_id,
            SUBENTRY_TYPE_AREA,
        ),
        context=SubentryFlowContext(
            source=SOURCE_USER,
        ),
    )

    second_result = await hass.config_entries.subentries.async_configure(
        second_flow["flow_id"],
        user_input={
            CONF_IS_CENTRAL: False,
            CONF_AREA_ID: area.id,
        },
    )

    assert second_result["type"] is FlowResultType.FORM
    assert second_result["errors"]["base"] == "area_already_monitored"

    assert sum(
        subentry.data.get(CONF_AREA_ID) == area.id
        for subentry in area_guard_entry.subentries.values()
    ) == 1


async def test_area_subentry_can_be_reconfigured(
    hass,
    area_guard_entry,
) -> None:
    """Change the monitored area through the reconfigure flow."""

    area_registry = ar.async_get(hass)
    living_room = area_registry.async_create("Wohnzimmer")
    bedroom = area_registry.async_create("Schlafzimmer")

    create_flow = await hass.config_entries.subentries.async_init(
        (
            area_guard_entry.entry_id,
            SUBENTRY_TYPE_AREA,
        ),
        context=SubentryFlowContext(
            source=SOURCE_USER,
        ),
    )

    create_result = await hass.config_entries.subentries.async_configure(
        create_flow["flow_id"],
        user_input={
            CONF_IS_CENTRAL: False,
            CONF_AREA_ID: living_room.id,
        },
    )

    assert create_result["type"] is FlowResultType.CREATE_ENTRY

    subentry = next(
        subentry
        for subentry in area_guard_entry.subentries.values()
        if subentry.unique_id == f"area:{living_room.id}"
    )

    reconfigure_flow = await hass.config_entries.subentries.async_init(
        (
            area_guard_entry.entry_id,
            SUBENTRY_TYPE_AREA,
        ),
        context=SubentryFlowContext(
            source=SOURCE_RECONFIGURE,
            entry_id=area_guard_entry.entry_id,
            subentry_id=subentry.subentry_id,
        ),
    )

    assert reconfigure_flow["type"] is FlowResultType.FORM
    assert reconfigure_flow["step_id"] == "reconfigure"

    reconfigure_result = (
        await hass.config_entries.subentries.async_configure(
            reconfigure_flow["flow_id"],
            user_input={
                CONF_IS_CENTRAL: False,
                CONF_AREA_ID: bedroom.id,
            },
        )
    )

    assert reconfigure_result["type"] is FlowResultType.ABORT
    assert reconfigure_result["reason"] == "reconfigure_successful"

    updated_subentry = area_guard_entry.subentries[subentry.subentry_id]

    assert updated_subentry.data[CONF_AREA_ID] == bedroom.id
    assert updated_subentry.unique_id == f"area:{bedroom.id}"


async def test_area_flow_stores_per_area_notification_profile(
    hass,
    area_guard_entry,
) -> None:
    """Store an individual notification profile in per-area mode."""

    area = ar.async_get(hass).async_create("Arbeitszimmer")

    async def async_notify(call):
        """Accept test notifications."""

    hass.services.async_register(
        "notify",
        "test",
        async_notify,
    )

    options = dict(area_guard_entry.options)
    options[CONF_NOTIFICATION_MODE] = NOTIFICATION_MODE_PER_AREA

    hass.config_entries.async_update_entry(
        area_guard_entry,
        options=options,
    )

    flow = await hass.config_entries.subentries.async_init(
        (
            area_guard_entry.entry_id,
            SUBENTRY_TYPE_AREA,
        ),
        context=SubentryFlowContext(
            source=SOURCE_USER,
        ),
    )

    assert flow["type"] is FlowResultType.FORM

    result = await hass.config_entries.subentries.async_configure(
        flow["flow_id"],
        user_input={
            CONF_IS_CENTRAL: False,
            CONF_AREA_ID: area.id,
            CONF_NOTIFICATIONS_ENABLED: True,
            CONF_NOTIFICATION_SERVICE: "notify.test",
            CONF_NOTIFY_BATTERY_WARNING: True,
            CONF_NOTIFY_BATTERY_CRITICAL: False,
            CONF_NOTIFY_OFFLINE: True,
            CONF_NOTIFY_RECOVERY: False,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY

    subentry = next(
        subentry
        for subentry in area_guard_entry.subentries.values()
        if subentry.unique_id == f"area:{area.id}"
    )

    profile = subentry.data[CONF_AREA_NOTIFICATIONS]

    assert profile == {
        CONF_NOTIFICATIONS_ENABLED: True,
        CONF_NOTIFICATION_SERVICE: "notify.test",
        CONF_NOTIFY_BATTERY_WARNING: True,
        CONF_NOTIFY_BATTERY_CRITICAL: False,
        CONF_NOTIFY_OFFLINE: True,
        CONF_NOTIFY_RECOVERY: False,
    }


async def test_area_flow_does_not_store_notification_profile_in_global_mode(
    hass,
    area_guard_entry,
) -> None:
    """Keep notification settings global when global mode is selected."""

    area = ar.async_get(hass).async_create("Küche")

    flow = await hass.config_entries.subentries.async_init(
        (
            area_guard_entry.entry_id,
            SUBENTRY_TYPE_AREA,
        ),
        context=SubentryFlowContext(
            source=SOURCE_USER,
        ),
    )

    result = await hass.config_entries.subentries.async_configure(
        flow["flow_id"],
        user_input={
            CONF_IS_CENTRAL: False,
            CONF_AREA_ID: area.id,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY

    subentry = next(
        subentry
        for subentry in area_guard_entry.subentries.values()
        if subentry.unique_id == f"area:{area.id}"
    )

    assert CONF_AREA_NOTIFICATIONS not in subentry.data