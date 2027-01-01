"""Shared fixtures for AreaGuard tests."""

from collections.abc import Generator
from unittest.mock import patch

import pytest
from pytest_homeassistant.common import MockConfigEntry, MockModule, mock_integration

from homeassistant.core import HomeAssistant, ServiceCall

from custom_components.area_guard.const import (
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_WARNING,
    CONF_IS_CENTRAL,
    CONF_MONITOR_AVAILABILITY,
    CONF_NAME,
    CONF_NOTIFICATIONS_ENABLED,
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_BATTERY_WARNING,
    DOMAIN,
)


@pytest.fixture
def area_guard_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Create a central AreaGuard config entry with notifications disabled."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="AreaGuard Central",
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
def mock_frontend_integration(hass: HomeAssistant) -> Generator[None]:
    """Mock frontend setup; backend tests do not need frontend assets."""

    mock_integration(hass, MockModule("frontend"))

    with (
        patch("homeassistant.components.frontend.add_extra_js_url"),
        patch("homeassistant.components.frontend.remove_extra_js_url"),
    ):
        yield
