"""Tests for the AreaGuard custom panel."""

from unittest.mock import AsyncMock, Mock

from custom_components.area_guard import panel


async def test_panel_registers_and_returns_cleanup(
    hass,
    tmp_path,
    monkeypatch,
) -> None:
    """Register the panel and remove it when unloaded."""

    bundle_path = tmp_path / "area-guard-panel.js"
    bundle_path.write_text(
        "customElements.define('area-guard-panel', class extends HTMLElement {});",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        panel,
        "PANEL_BUNDLE_PATH",
        bundle_path,
    )

    register_panel = AsyncMock()
    remove_panel = Mock()

    monkeypatch.setattr(
        panel.panel_custom,
        "async_register_panel",
        register_panel,
    )
    monkeypatch.setattr(
        panel.frontend,
        "async_panel_exists",
        Mock(return_value=False),
    )
    monkeypatch.setattr(
        panel.frontend,
        "async_remove_panel",
        remove_panel,
    )

    cleanup = await panel.async_setup_panel(hass)

    register_panel.assert_awaited_once()

    registration = register_panel.await_args.kwargs

    assert registration["frontend_url_path"] == "area-guard"
    assert registration["webcomponent_name"] == "area-guard-panel"
    assert registration["sidebar_title"] == "AreaGuard"
    assert registration["sidebar_icon"] == "mdi:shield-check"
    assert registration["embed_iframe"] is True
    assert registration["require_admin"] is True
    assert registration["config_panel_domain"] == "area_guard"

    assert registration["module_url"].startswith(
        "/area_guard/panel/area-guard-panel.js?v="
    )

    cleanup()

    remove_panel.assert_called_once_with(
        hass,
        "area-guard",
        warn_if_unknown=False,
    )


async def test_panel_is_skipped_when_bundle_is_missing(
    hass,
    tmp_path,
    monkeypatch,
) -> None:
    """Do not register a panel when no frontend build exists."""

    missing_bundle = tmp_path / "missing-panel.js"

    monkeypatch.setattr(
        panel,
        "PANEL_BUNDLE_PATH",
        missing_bundle,
    )

    register_panel = AsyncMock()

    monkeypatch.setattr(
        panel.panel_custom,
        "async_register_panel",
        register_panel,
    )

    cleanup = await panel.async_setup_panel(hass)

    register_panel.assert_not_awaited()

    # The returned cleanup callback must remain safe to call.
    cleanup()