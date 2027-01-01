"""Shared fixtures for AreaGuard tests."""

from collections.abc import Generator

import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    MockModule,
    mock_integration,
)

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.core import HomeAssistant, ServiceCall

from custom_components.area_guard.const import (
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_ENABLED_MODULES,
    CONF_HEALTH_SCORE_ENABLED,
    CONF_IS_CENTRAL,
    CONF_MONITOR_AVAILABILITY,
    CONF_NAME,
    CONF_NOTIFICATIONS_ENABLED,
    CONF_NOTIFICATION_MODE,
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    DEFAULT_ENABLED_MODULES,
    DEFAULT_HEALTH_SCORE_ENABLED,
    DEFAULT_NOTIFICATION_MODE,
    DOMAIN,
    SUBENTRY_TYPE_AREA,
)


@pytest.fixture
def area_guard_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Create a central AreaGuard main entry with one central subentry."""

    legacy_data = {
        CONF_NAME: "AreaGuard Central",
        CONF_IS_CENTRAL: True,
        CONF_BATTERY_WARNING: DEFAULT_BATTERY_WARNING,
        CONF_BATTERY_CRITICAL: DEFAULT_BATTERY_CRITICAL,
        CONF_MONITOR_AVAILABILITY: False,
        CONF_NOTIFICATIONS_ENABLED: False,
    }

    global_options = {
        CONF_BATTERY_WARNING: DEFAULT_BATTERY_WARNING,
        CONF_BATTERY_CRITICAL: DEFAULT_BATTERY_CRITICAL,
        CONF_MONITOR_AVAILABILITY: False,
        # ConfigEntry options must contain JSON-serializable values.
        CONF_ENABLED_MODULES: sorted(DEFAULT_ENABLED_MODULES),
        CONF_HEALTH_SCORE_ENABLED: DEFAULT_HEALTH_SCORE_ENABLED,
        CONF_NOTIFICATIONS_ENABLED: False,
        CONF_NOTIFICATION_MODE: DEFAULT_NOTIFICATION_MODE,
    }

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="AreaGuard",
        data=legacy_data,
        options=global_options,
        subentries_data=[
            {
                "subentry_type": SUBENTRY_TYPE_AREA,
                "title": "AreaGuard Central",
                "unique_id": "area_guard_central",
                "data": {
                    CONF_NAME: "AreaGuard Central",
                    CONF_IS_CENTRAL: True,
                },
            },
        ],
    )

    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def legacy_area_guard_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Create a legacy AreaGuard entry without config subentries."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="AreaGuard Central",
        unique_id="legacy_area_guard_central",
        data={
            CONF_NAME: "AreaGuard Central",
            CONF_IS_CENTRAL: True,
            CONF_BATTERY_WARNING: DEFAULT_BATTERY_WARNING,
            CONF_BATTERY_CRITICAL: DEFAULT_BATTERY_CRITICAL,
            CONF_MONITOR_AVAILABILITY: False,
            CONF_NOTIFICATIONS_ENABLED: False,
        },
    )

    entry.add_to_hass(hass)
    return entry


@pytest.fixture(autouse=True)
def persistent_notification_services(
    hass: HomeAssistant,
) -> Generator[None]:
    """Provide harmless persistent-notification services for lifecycle tests."""

    async def async_noop(call: ServiceCall) -> None:
        """Accept a notification service call without external side effects."""

    for service in ("create", "dismiss"):
        if not hass.services.has_service("persistent_notification", service):
            hass.services.async_register(
                "persistent_notification",
                service,
                async_noop,
            )

    yield


@pytest.fixture(autouse=True)
def mock_frontend_integration(
    hass: HomeAssistant,
) -> Generator[None]:
    """Mock frontend setup; backend tests do not need frontend assets."""

    mock_integration(hass, MockModule("frontend"))
    hass.data[DATA_EXTRA_MODULE_URL] = set()

    yield