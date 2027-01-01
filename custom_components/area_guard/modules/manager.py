
"""Manager for AreaGuard monitoring modules."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .base import MonitoringModule

_LOGGER = logging.getLogger(__name__)


class ModuleManager:
    """Manage the lifecycle of AreaGuard monitoring modules."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the module manager."""
        self.hass = hass
        self.entry = entry
        self._modules: dict[str, MonitoringModule] = {}
        self._modules_requiring_unload: dict[str, MonitoringModule] = {}

    def register(self, module: MonitoringModule) -> None:
        """Register a monitoring module."""
        if module.module_id in self._modules:
            raise ValueError(
                f"Module '{module.module_id}' is already registered"
            )

        self._modules[module.module_id] = module

    async def async_setup(self, enabled_modules: set[str]) -> None:
        """Set up enabled monitoring modules."""
        unknown_modules = enabled_modules - self._modules.keys()

        if unknown_modules:
            raise ValueError(
                f"Unknown monitoring modules: {', '.join(sorted(unknown_modules))}"
            )

        for module_id in sorted(enabled_modules):
            if module_id in self._modules_requiring_unload:
                continue

            module = self._modules[module_id]

            try:
                await module.async_setup()
            except Exception:
                _LOGGER.exception(
                    "Failed to set up monitoring module '%s'",
                    module_id,
                )

                try:
                    cleanup_success = await module.async_unload()
                except Exception:
                    self._modules_requiring_unload[module_id] = module
                    _LOGGER.exception(
                        "Failed to clean up module '%s' after setup failure",
                        module_id,
                    )
                else:
                    if not cleanup_success:
                        self._modules_requiring_unload[module_id] = module
                        _LOGGER.warning(
                            "Failed to clean up module '%s' after setup failure",
                            module_id,
                        )

                continue

            self._modules_requiring_unload[module_id] = module

    async def async_unload(self) -> bool:
        """Unload all modules requiring cleanup."""
        unload_success = True

        for module_id, module in reversed(
            list(self._modules_requiring_unload.items())
        ):
            try:
                if await module.async_unload():
                    self._modules_requiring_unload.pop(module_id)
                else:
                    unload_success = False
                    _LOGGER.warning(
                        "Failed to unload monitoring module '%s'",
                        module_id,
                    )
            except Exception:
                unload_success = False
                _LOGGER.exception(
                    "Error unloading monitoring module '%s'",
                    module_id,
                )

        return unload_success
