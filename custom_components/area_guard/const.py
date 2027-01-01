
"""Constants for AreaGuard."""

DOMAIN = "area_guard"

CONF_NAME = "name"
CONF_AREA_ID = "area_id"
CONF_IS_CENTRAL = "is_central"

# Monitoring module configuration
CONF_ENABLED_MODULES = "enabled_modules"

MODULE_BATTERY = "battery"

# Existing installations without an explicit module selection
# continue to use Battery Monitoring.
DEFAULT_ENABLED_MODULES = frozenset({
    MODULE_BATTERY,
})

# Battery monitoring settings
CONF_BATTERY_WARNING = "battery_warning"
CONF_BATTERY_CRITICAL = "battery_critical"
CONF_MONITOR_AVAILABILITY = "monitor_availability"

# Notification settings
CONF_NOTIFICATIONS_ENABLED = "notifications_enabled"
CONF_NOTIFICATION_SERVICE = "notification_service"
CONF_NOTIFY_BATTERY_WARNING = "notify_battery_warning"
CONF_NOTIFY_BATTERY_CRITICAL = "notify_battery_critical"
CONF_NOTIFY_OFFLINE = "notify_offline"
CONF_NOTIFY_RECOVERY = "notify_recovery"

DEFAULT_BATTERY_WARNING = 25
DEFAULT_BATTERY_CRITICAL = 10

# Default notification settings
DEFAULT_NOTIFICATIONS_ENABLED = False
DEFAULT_NOTIFY_BATTERY_WARNING = True
DEFAULT_NOTIFY_BATTERY_CRITICAL = True
DEFAULT_NOTIFY_OFFLINE = True
DEFAULT_NOTIFY_RECOVERY = True
