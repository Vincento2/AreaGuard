/** AreaGuard WebSocket API client. */

export interface HomeAssistantConnection {
  callWS<T = unknown>(
    message: Record<string, unknown>,
  ): Promise<T>

  states?: Record<string, unknown>

  locale?: {
    language?: string
  }

  config?: {
    language?: string
  }
}

export interface NotificationSettings {
  notifications_enabled: boolean
  notification_service: string | null
  notify_battery_warning: boolean
  notify_battery_critical: boolean
  notify_offline: boolean
  notify_recovery: boolean
}

export interface GlobalSettings {
  battery_warning: number
  battery_critical: number
  monitor_availability: boolean
  enabled_modules: string[]
  notification_mode: 'global' | 'per_area'
  notifications: NotificationSettings
}

export interface AreaEffectiveSettings {
  battery_warning: number
  battery_critical: number
  monitor_availability: boolean
  enabled_modules: string[]
  notifications: NotificationSettings
}

export interface AreaOverrides {
  settings: Record<string, number | boolean>
  modules: Record<string, boolean>
  notifications: Partial<NotificationSettings>
}

export interface MonitoringInstance {
  subentry_id: string
  title: string
  is_central: boolean
  area_id: string | null
  area_name: string | null
  effective: AreaEffectiveSettings
  overrides: AreaOverrides
}

export interface AreaGuardConfiguration {
  entry_id: string
  global_settings: GlobalSettings
  instances: MonitoringInstance[]
  available_areas: Array<{
    area_id: string
    name: string
  }>
  notification_services: Array<{
    label: string
    value: string
  }>
  available_modules: Array<{
    id: string
    enabled: boolean
  }>
}

interface UpdateResult {
  success: boolean
  changed: boolean
}

export async function fetchConfiguration(
  hass: HomeAssistantConnection,
): Promise<AreaGuardConfiguration> {
  return hass.callWS<AreaGuardConfiguration>({
    type: 'area_guard/config/get',
  })
}

export async function updateGlobalSettings(
  hass: HomeAssistantConnection,
  updates: Record<string, unknown>,
): Promise<UpdateResult> {
  return hass.callWS<UpdateResult>({
    type: 'area_guard/config/update_global',
    updates,
  })
}

export async function updateAreaSettings(
  hass: HomeAssistantConnection,
  subentryId: string,
  updates: Record<string, unknown>,
): Promise<UpdateResult> {
  return hass.callWS<UpdateResult>({
    type: 'area_guard/config/update_area',
    subentry_id: subentryId,
    updates,
  })
}

export async function sendTestNotification(
  hass: HomeAssistantConnection,
  subentryId?: string,
): Promise<{ success: boolean }> {
  return hass.callWS({
    type: 'area_guard/config/test_notification',
    ...(subentryId ? { subentry_id: subentryId } : {}),
  })
}