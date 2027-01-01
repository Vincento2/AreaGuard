"""Constants for AreaGuard."""

DOMAIN = "area_guard"

CONF_NAME = "name"
CONF_AREA_ID = "area_id"
CONF_IS_CENTRAL = "is_central"

# Monitoring module configuration
CONF_ENABLED_MODULES = "enabled_modules"

MODULE_BATTERY = "battery"

# Existing installations without an explicit module selection
# continue to use the default Battery Monitoring module.
DEFAULT_ENABLED_MODULES = frozenset({
    MODULE_BATTERY,
})

# Global and area-specific configuration
CONF_HEALTH_SCORE_ENABLED = "health_score_enabled"

CONF_NOTIFICATION_MODE = "notification_mode"
NOTIFICATION_MODE_GLOBAL = "global"
NOTIFICATION_MODE_PER_AREA = "per_area"
DEFAULT_NOTIFICATION_MODE = NOTIFICATION_MODE_GLOBAL

CONF_AREA_OVERRIDES = "area_overrides"
CONF_MODULE_OVERRIDES = "module_overrides"
CONF_AREA_NOTIFICATIONS = "area_notifications"

DEFAULT_HEALTH_SCORE_ENABLED = True

# Battery monitoring settings
CONF_BATTERY_WARNING = "battery_warning"
CONF_BATTERY_CRITICAL = "battery_critical"
CONF_MONITOR_AVAILABILITY = "monitor_availability"

DEFAULT_BATTERY_WARNING = 25
DEFAULT_BATTERY_CRITICAL = 10
DEFAULT_MONITOR_AVAILABILITY = True

# Notification settings
CONF_NOTIFICATIONS_ENABLED = "notifications_enabled"
CONF_NOTIFICATION_SERVICE = "notification_service"
CONF_NOTIFY_BATTERY_WARNING = "notify_battery_warning"
CONF_NOTIFY_BATTERY_CRITICAL = "notify_battery_critical"
CONF_NOTIFY_OFFLINE = "notify_offline"
CONF_NOTIFY_RECOVERY = "notify_recovery"

# Default notification settings
DEFAULT_NOTIFICATIONS_ENABLED = False
DEFAULT_NOTIFY_BATTERY_WARNING = True
DEFAULT_NOTIFY_BATTERY_CRITICAL = True
DEFAULT_NOTIFY_OFFLINE = True
DEFAULT_NOTIFY_RECOVERY = True

# Config subentries
SUBENTRY_TYPE_AREA = "area"
CONF_LEGACY_INSTANCE_ID = "legacy_instance_id"

# Migration state
CONF_MIGRATION_PENDING = "migration_pending"