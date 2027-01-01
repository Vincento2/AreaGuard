<script setup lang="ts">
import {
  computed,
  inject,
  reactive,
  ref,
  shallowRef,
  watch,
  type ShallowRef,
} from 'vue'

import {
  fetchConfiguration,
  sendTestNotification,
  updateAreaSettings,
  updateGlobalSettings,
  type AreaGuardConfiguration,
  type HomeAssistantConnection,
  type MonitoringInstance,
} from './services/areaGuardApi'

import areaGuardIcon from '../../custom_components/area_guard/brand/icon@2x.png?inline'

type Page = 'overview' | 'general' | 'instance'

const hass = inject<ShallowRef<HomeAssistantConnection | null>>(
  'areaGuardHass',
  shallowRef(null),
)

const config = shallowRef<AreaGuardConfiguration | null>(null)

const currentPage = ref<Page>('overview')
const selectedInstanceId = ref<string | null>(null)

const loading = ref(true)
const saving = ref(false)

const errorMessage = ref('')
const successMessage = ref('')

const globalForm = reactive({
  battery_warning: 25,
  battery_critical: 10,
  monitor_availability: true,
  notification_mode: 'global' as 'global' | 'per_area',
  batteryModuleEnabled: true,

  notifications: {
    notifications_enabled: false,
    notification_service: null as string | null,
    notify_battery_warning: true,
    notify_battery_critical: true,
    notify_offline: true,
    notify_recovery: true,
  },
})

const areaForm = reactive({
  warningOverride: false,
  battery_warning: 25,

  criticalOverride: false,
  battery_critical: 10,

  availabilityOverride: false,
  monitor_availability: true,

  moduleOverride: false,
  batteryModuleEnabled: true,

  notifications: {
    notifications_enabled: false,
    notification_service: null as string | null,
    notify_battery_warning: true,
    notify_battery_critical: true,
    notify_offline: true,
    notify_recovery: true,
  },
})

const translations = {
  de: {
    overview: 'Übersicht',
    general: 'Allgemeine Einstellungen',
    instances: 'Überwachungsinstanzen',

    overviewTitle: 'Alles im Blick.',
    overviewDescription:
      'Hier verwaltest du die Überwachung deines Smart Homes.',

    connection: 'Home-Assistant-Verbindung',
    connected: 'Verbunden',
    waiting: 'Warte auf Verbindung',

    monitoredInstances: 'Überwachungsinstanzen',
    entities: 'Home-Assistant-Entitäten',

    generalTitle: 'Allgemeine Einstellungen',
    generalDescription:
      'Hier legst du die globalen Einstellungen für AreaGuard fest.',

    batterySettings: 'Batterieüberwachung',
    batterySettingsDescription:
      'Lege die globalen Warn- und kritischen Schwellenwerte fest.',

    batteryWarning: 'Batteriewarnung ab',
    batteryCritical: 'Kritischer Batteriestand ab',
    availability: 'Geräteverfügbarkeit überwachen',
    availabilityDescription:
      'Erkennt, wenn Geräte nicht mehr erreichbar sind.',
    percent: 'Prozent',

    modulesTitle: 'Monitoring-Module',
    modulesDescription:
      'Aktiviere oder deaktiviere die global verfügbaren Überwachungsmodule.',
    batteryModule: 'Batterieüberwachung',
    batteryModuleDescription:
      'Überwacht Batteriestände, Warnungen und kritische Batteriezustände.',
    globallyDisabled:
      'Ist dieses Modul global deaktiviert, kann es in einzelnen Bereichen nicht aktiviert werden.',

    notificationsTitle: 'Benachrichtigungen',
    notificationsDescription:
      'Lege fest, wie AreaGuard Benachrichtigungen versendet.',
    notificationMode: 'Benachrichtigungsmodus',
    globalMode: 'Global',
    areaMode: 'Individuell pro Überwachungsinstanz',
    notificationsEnabled: 'Benachrichtigungen aktivieren',
    notificationService: 'Benachrichtigungsdienst',
    chooseService: 'Dienst auswählen',
    batteryWarnings: 'Batteriewarnungen',
    criticalWarnings: 'Kritische Batteriewarnungen',
    offlineMessages: 'Meldungen bei nicht erreichbaren Geräten',
    recoveryMessages: 'Meldungen bei wieder erreichbaren Geräten',
    testNotification: 'Testbenachrichtigung senden',

    globalNotificationInfo:
      'Diese Einstellungen gelten für alle Überwachungsinstanzen.',
    areaNotificationInfo:
      'Die Benachrichtigungen werden individuell in den Einstellungen der jeweiligen Überwachungsinstanz konfiguriert.',

    instanceTitle: 'Überwachungsinstanz',
    central: 'Zentralüberwachung',
    area: 'Bereich',
    noArea: 'Kein Bereich',

    individualSettings: 'Individuelle Einstellungen',
    inheritSetting: 'Globale Einstellung verwenden',
    useOwnSetting: 'Eigene Einstellung verwenden',
    areaBatteryWarning: 'Individueller Warnwert',
    areaBatteryCritical: 'Individueller kritischer Wert',
    areaAvailability: 'Individuelle Verfügbarkeitsüberwachung',

    individualModule: 'Individuelle Modulkonfiguration',
    useGlobalModule: 'Globale Moduleinstellung verwenden',
    enableAreaModule: 'Batterieüberwachung in diesem Bereich aktivieren',

    save: 'Änderungen speichern',
    saving: 'Wird gespeichert …',
    saved: 'Änderungen gespeichert.',
    loading: 'Konfiguration wird geladen …',
    loadError: 'Konfiguration konnte nicht geladen werden.',
    noConfiguration: 'Keine AreaGuard-Konfiguration gefunden.',
    noInstances: 'Keine Überwachungsinstanzen vorhanden.',
    selectInstance: 'Wähle eine Überwachungsinstanz aus.',
    testSent: 'Testbenachrichtigung wurde gesendet.',
    testFailed: 'Testbenachrichtigung konnte nicht gesendet werden.',

    currentValue: 'Aktueller Wert',
    inherited: 'Global übernommen',
    individual: 'Individuell eingestellt',
    disabled: 'Aus',

    footer: 'AreaGuard · 0.1.3',
  },

  en: {
    overview: 'Overview',
    general: 'General settings',
    instances: 'Monitoring instances',

    overviewTitle: 'Everything at a glance.',
    overviewDescription:
      'Manage your smart home monitoring from one central place.',

    connection: 'Home Assistant connection',
    connected: 'Connected',
    waiting: 'Waiting for connection',

    monitoredInstances: 'Monitoring instances',
    entities: 'Home Assistant entities',

    generalTitle: 'General settings',
    generalDescription:
      'Configure the global AreaGuard settings here.',

    batterySettings: 'Battery monitoring',
    batterySettingsDescription:
      'Set the global warning and critical battery thresholds.',

    batteryWarning: 'Battery warning threshold',
    batteryCritical: 'Critical battery threshold',
    availability: 'Monitor device availability',
    availabilityDescription:
      'Detects when devices become unavailable.',
    percent: 'Percent',

    modulesTitle: 'Monitoring modules',
    modulesDescription:
      'Enable or disable globally available monitoring modules.',
    batteryModule: 'Battery monitoring',
    batteryModuleDescription:
      'Monitors battery levels, warnings and critical battery conditions.',
    globallyDisabled:
      'When this module is disabled globally, individual areas cannot enable it.',

    notificationsTitle: 'Notifications',
    notificationsDescription:
      'Configure how AreaGuard sends notifications.',
    notificationMode: 'Notification mode',
    globalMode: 'Global',
    areaMode: 'Individually per monitoring instance',
    notificationsEnabled: 'Enable notifications',
    notificationService: 'Notification service',
    chooseService: 'Select service',
    batteryWarnings: 'Battery warnings',
    criticalWarnings: 'Critical battery alerts',
    offlineMessages: 'Notifications for unavailable devices',
    recoveryMessages: 'Notifications when devices recover',
    testNotification: 'Send test notification',

    globalNotificationInfo:
      'These settings apply to all monitoring instances.',
    areaNotificationInfo:
      'Notifications are configured individually in each monitoring instance.',

    instanceTitle: 'Monitoring instance',
    central: 'Central monitoring',
    area: 'Area',
    noArea: 'No area',

    individualSettings: 'Individual settings',
    inheritSetting: 'Use global setting',
    useOwnSetting: 'Use individual setting',
    areaBatteryWarning: 'Individual warning threshold',
    areaBatteryCritical: 'Individual critical threshold',
    areaAvailability: 'Individual availability monitoring',

    individualModule: 'Individual module configuration',
    useGlobalModule: 'Use global module setting',
    enableAreaModule: 'Enable battery monitoring in this area',

    save: 'Save changes',
    saving: 'Saving …',
    saved: 'Changes saved.',
    loading: 'Loading configuration …',
    loadError: 'Could not load configuration.',
    noConfiguration: 'No AreaGuard configuration found.',
    noInstances: 'No monitoring instances available.',
    selectInstance: 'Select a monitoring instance.',
    testSent: 'Test notification sent.',
    testFailed: 'Could not send test notification.',

    currentValue: 'Current value',
    inherited: 'Inherited globally',
    individual: 'Individually configured',
    disabled: 'Off',

    footer: 'AreaGuard · 0.1.3',
  },
}

const language = computed(() => {
  const value = (
    hass.value?.locale?.language ??
    hass.value?.config?.language ??
    'en'
  ).toLowerCase()

  return value.startsWith('de') ? 'de' : 'en'
})

const text = computed(() => translations[language.value])

const isConnected = computed(() => hass.value !== null)

const entityCount = computed(() => {
  return Object.keys(hass.value?.states ?? {}).length
})

const instances = computed(() => config.value?.instances ?? [])

const selectedInstance = computed<MonitoringInstance | null>(() => {
  if (!selectedInstanceId.value) {
    return null
  }

  return (
    instances.value.find(
      (instance) => instance.subentry_id === selectedInstanceId.value,
    ) ?? null
  )
})

const globalBatteryEnabled = computed(() => {
  return globalForm.batteryModuleEnabled
})

function clearMessages(): void {
  errorMessage.value = ''
  successMessage.value = ''
}

function applyConfiguration(
  configuration: AreaGuardConfiguration,
): void {
  config.value = configuration

  const global = configuration.global_settings

  globalForm.battery_warning = global.battery_warning
  globalForm.battery_critical = global.battery_critical
  globalForm.monitor_availability = global.monitor_availability
  globalForm.notification_mode = global.notification_mode

  globalForm.batteryModuleEnabled =
    global.enabled_modules.includes('battery')

  Object.assign(
    globalForm.notifications,
    global.notifications,
  )

  if (
    selectedInstanceId.value &&
    !configuration.instances.some(
      (instance) => instance.subentry_id === selectedInstanceId.value,
    )
  ) {
    selectedInstanceId.value = null

    if (currentPage.value === 'instance') {
      currentPage.value = 'overview'
    }
  }

  if (selectedInstance.value) {
    loadAreaForm(selectedInstance.value)
  }
}

async function loadConfiguration(
  showLoading = true,
): Promise<void> {
  const connection = hass.value

  if (!connection) {
    return
  }

  if (showLoading) {
    loading.value = true
  }

  clearMessages()

  try {
    const result = await fetchConfiguration(connection)
    applyConfiguration(result)
  } catch (error) {
    console.error('AreaGuard configuration loading failed:', error)

    errorMessage.value = error instanceof Error
      ? error.message
      : text.value.loadError
  } finally {
    loading.value = false
  }
}

watch(
  () => hass.value,
  (connection) => {
    if (connection) {
      void loadConfiguration()
    }
  },
  {
    immediate: true,
  },
)

function openPage(page: 'overview' | 'general'): void {
  currentPage.value = page
  selectedInstanceId.value = null
  clearMessages()
}

function loadAreaForm(instance: MonitoringInstance): void {
  const settings = instance.overrides.settings
  const modules = instance.overrides.modules
  const notifications = instance.effective.notifications

  areaForm.warningOverride =
    Object.hasOwn(settings, 'battery_warning')

  areaForm.battery_warning =
    areaForm.warningOverride
      ? Number(settings.battery_warning)
      : instance.effective.battery_warning

  areaForm.criticalOverride =
    Object.hasOwn(settings, 'battery_critical')

  areaForm.battery_critical =
    areaForm.criticalOverride
      ? Number(settings.battery_critical)
      : instance.effective.battery_critical

  areaForm.availabilityOverride =
    Object.hasOwn(settings, 'monitor_availability')

  areaForm.monitor_availability =
    areaForm.availabilityOverride
      ? Boolean(settings.monitor_availability)
      : instance.effective.monitor_availability

  areaForm.moduleOverride =
    Object.hasOwn(modules, 'battery')

  areaForm.batteryModuleEnabled =
    areaForm.moduleOverride
      ? Boolean(modules.battery)
      : instance.effective.enabled_modules.includes('battery')

  Object.assign(areaForm.notifications, notifications)
}

function openInstance(instance: MonitoringInstance): void {
  selectedInstanceId.value = instance.subentry_id
  loadAreaForm(instance)
  currentPage.value = 'instance'
  clearMessages()
}

async function performSave(
  saveAction: () => Promise<unknown>,
): Promise<void> {
  if (!hass.value) {
    return
  }

  saving.value = true
  clearMessages()

  try {
    await saveAction()
    await loadConfiguration(false)
    successMessage.value = text.value.saved
  } catch (error) {
    console.error('AreaGuard settings update failed:', error)

    errorMessage.value = error instanceof Error
      ? error.message
      : 'Could not save AreaGuard settings.'
  } finally {
    saving.value = false
  }
}

async function saveGeneralSettings(): Promise<void> {
  if (!hass.value || !config.value) {
    return
  }

  const enabledModules = new Set(
    config.value.global_settings.enabled_modules,
  )

  if (globalForm.batteryModuleEnabled) {
    enabledModules.add('battery')
  } else {
    enabledModules.delete('battery')
  }

  const updates: Record<string, unknown> = {
    battery_warning: globalForm.battery_warning,
    battery_critical: globalForm.battery_critical,
    monitor_availability: globalForm.monitor_availability,
    enabled_modules: [...enabledModules],
    notification_mode: globalForm.notification_mode,
  }

  // The global notification profile is only updated when global mode
  // is selected. Per-area notification settings remain untouched.
  if (globalForm.notification_mode === 'global') {
    Object.assign(updates, globalForm.notifications)
  }

  await performSave(() =>
    updateGlobalSettings(hass.value!, updates),
  )
}

async function saveInstanceSettings(): Promise<void> {
  if (!hass.value || !selectedInstance.value) {
    return
  }

  const overrides: Record<string, number | boolean | null> = {
    battery_warning: areaForm.warningOverride
      ? areaForm.battery_warning
      : null,

    battery_critical: areaForm.criticalOverride
      ? areaForm.battery_critical
      : null,

    monitor_availability: areaForm.availabilityOverride
      ? areaForm.monitor_availability
      : null,
  }

  const updates: Record<string, unknown> = {
    area_overrides: overrides,

    module_overrides: {
      battery: areaForm.moduleOverride
        ? areaForm.batteryModuleEnabled
        : null,
    },
  }

  if (config.value?.global_settings.notification_mode === 'per_area') {
    updates.area_notifications = {
      ...areaForm.notifications,
    }
  }

  await performSave(() =>
    updateAreaSettings(
      hass.value!,
      selectedInstance.value!.subentry_id,
      updates,
    ),
  )
}

async function testNotification(): Promise<void> {
  if (!hass.value) {
    return
  }

  saving.value = true
  clearMessages()

  try {
    await sendTestNotification(
      hass.value,
      config.value?.global_settings.notification_mode === 'per_area'
        ? selectedInstance.value?.subentry_id
        : undefined,
    )

    successMessage.value = text.value.testSent
  } catch (error) {
    console.error('AreaGuard test notification failed:', error)

    errorMessage.value = error instanceof Error
      ? error.message
      : text.value.testFailed
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <main class="panel-shell">
    <!-- HEADER AND MAIN NAVIGATION -->
    <header class="app-header">
      <div class="header-topline">
        <div class="header-brand">
          <div class="brand-mark">
            <img
              class="brand-icon"
              :src="areaGuardIcon"
              alt="AreaGuard"
            />
          </div>

          <div class="brand-name">
            AreaGuard
          </div>
        </div>

        <div class="header-status">
          <span
            class="connection-indicator"
            :class="{ connected: isConnected }"
          >
            <span class="status-dot"></span>

            {{
              isConnected
                ? text.connected
                : text.waiting
            }}
          </span>
        </div>
      </div>

      <nav
        class="main-navigation"
        aria-label="AreaGuard navigation"
      >
        <button
          type="button"
          class="navigation-item"
          :class="{ active: currentPage === 'overview' }"
          :aria-current="currentPage === 'overview' ? 'page' : undefined"
          @click="openPage('overview')"
        >
          <span class="nav-icon">⌂</span>
          <span>{{ text.overview }}</span>
        </button>

        <button
          type="button"
          class="navigation-item"
          :class="{ active: currentPage === 'general' }"
          :aria-current="currentPage === 'general' ? 'page' : undefined"
          @click="openPage('general')"
        >
          <span class="nav-icon">⚙</span>
          <span>{{ text.general }}</span>
        </button>

        <span class="navigation-divider"></span>

        <span class="navigation-group-label">
          {{ text.instances }}
        </span>

        <button
          v-for="instance in instances"
          :key="instance.subentry_id"
          type="button"
          class="navigation-item instance-navigation-item"
          :class="{
            active:
              currentPage === 'instance' &&
              selectedInstanceId === instance.subentry_id,
          }"
          :aria-current="
            currentPage === 'instance' &&
            selectedInstanceId === instance.subentry_id
              ? 'page'
              : undefined
          "
          :title="instance.title"
          @click="openInstance(instance)"
        >
          <span class="nav-instance-dot"></span>
          <span class="nav-instance-name">
            {{ instance.title }}
          </span>
        </button>

        <span
          v-if="!loading && instances.length === 0"
          class="navigation-empty"
        >
          {{ text.noInstances }}
        </span>
      </nav>
    </header>

    <!-- MAIN CONTENT -->
    <section class="main-shell">
      <div class="page-content">
        <div
          v-if="loading"
          class="loading-state"
        >
          {{ text.loading }}
        </div>

        <div
          v-else-if="!config"
          class="empty-state"
        >
          <h2>{{ text.noConfiguration }}</h2>

          <button
            type="button"
            class="primary-button"
            @click="loadConfiguration()"
          >
            {{ text.overview }}
          </button>
        </div>

        <template v-else>
          <div
            v-if="errorMessage"
            class="feedback-message error-message"
            role="alert"
          >
            {{ errorMessage }}
          </div>

          <div
            v-if="successMessage"
            class="feedback-message success-message"
            role="status"
          >
            {{ successMessage }}
          </div>

          <!-- OVERVIEW -->
          <section
            v-if="currentPage === 'overview'"
            class="view-section"
          >
            <div class="page-intro">
              <div class="eyebrow">
                AREA GUARD
              </div>

              <h1>{{ text.overviewTitle }}</h1>

              <p class="intro-description">
                {{ text.overviewDescription }}
              </p>
            </div>

            <div class="summary-grid">
              <article class="summary-card">
                <div class="summary-label">
                  {{ text.monitoredInstances }}
                </div>

                <div class="summary-value">
                  {{ instances.length }}
                </div>

                <div class="summary-description">
                  {{ text.instances }}
                </div>
              </article>

              <article class="summary-card">
                <div class="summary-label">
                  {{ text.entities }}
                </div>

                <div class="summary-value">
                  {{ entityCount }}
                </div>

                <div class="summary-description">
                  Home Assistant
                </div>
              </article>
            </div>

            <section class="content-card instance-list-card">
              <div class="card-heading">
                <div>
                  <h2>{{ text.instances }}</h2>
                  <p>{{ text.overviewDescription }}</p>
                </div>
              </div>

              <div
                v-if="instances.length === 0"
                class="empty-state compact-empty-state"
              >
                {{ text.noInstances }}
              </div>

              <button
                v-for="instance in instances"
                :key="instance.subentry_id"
                type="button"
                class="instance-row"
                @click="openInstance(instance)"
              >
                <div class="instance-leading-icon">
                  {{ instance.is_central ? '⌂' : '▤' }}
                </div>

                <div class="instance-row-main">
                  <strong>{{ instance.title }}</strong>

                  <span>
                    {{
                      instance.is_central
                        ? text.central
                        : instance.area_name ?? text.noArea
                    }}
                  </span>
                </div>

                <span class="instance-status">
                  {{ text.connected }}
                </span>

                <span class="row-arrow">›</span>
              </button>
            </section>
          </section>

          <!-- GENERAL SETTINGS -->
          <section
            v-else-if="currentPage === 'general'"
            class="view-section"
          >
            <div class="section-heading">
              <div>
                <div class="eyebrow">AREA GUARD</div>
                <h1>{{ text.generalTitle }}</h1>
                <p>{{ text.generalDescription }}</p>
              </div>
            </div>

            <!-- BATTERY SETTINGS -->
            <section class="content-card">
              <div class="card-heading">
                <div>
                  <h2>{{ text.batterySettings }}</h2>
                  <p>{{ text.batterySettingsDescription }}</p>
                </div>
              </div>

              <div class="form-grid">
                <label class="field threshold-field">
                  <span>{{ text.batteryWarning }}</span>

                  <div class="number-field">
                    <input
                      v-model.number="globalForm.battery_warning"
                      type="number"
                      min="1"
                      max="100"
                    />
                    <span>%</span>
                  </div>
                </label>

                <label class="field threshold-field">
                  <span>{{ text.batteryCritical }}</span>

                  <div class="number-field">
                    <input
                      v-model.number="globalForm.battery_critical"
                      type="number"
                      min="0"
                      max="100"
                    />
                    <span>%</span>
                  </div>
                </label>
              </div>

              <div class="setting-row">
                <div class="setting-copy">
                  <strong>{{ text.availability }}</strong>
                  <span>{{ text.availabilityDescription }}</span>
                </div>

                <label class="switch">
                  <input
                    v-model="globalForm.monitor_availability"
                    type="checkbox"
                  />
                  <span class="switch-track"></span>
                </label>
              </div>
            </section>

            <!-- MODULE SETTINGS -->
            <section class="content-card">
              <div class="card-heading">
                <div>
                  <h2>{{ text.modulesTitle }}</h2>
                  <p>{{ text.modulesDescription }}</p>
                </div>
              </div>

              <div class="module-row">
                <div class="module-icon">▥</div>

                <div class="module-copy">
                  <strong>{{ text.batteryModule }}</strong>
                  <span>{{ text.batteryModuleDescription }}</span>
                  <small>{{ text.globallyDisabled }}</small>
                </div>

                <label class="switch">
                  <input
                    v-model="globalForm.batteryModuleEnabled"
                    type="checkbox"
                  />
                  <span class="switch-track"></span>
                </label>
              </div>
            </section>

            <!-- NOTIFICATION SETTINGS -->
            <section class="content-card">
              <div class="card-heading">
                <div>
                  <h2>{{ text.notificationsTitle }}</h2>
                  <p>{{ text.notificationsDescription }}</p>
                </div>
              </div>

              <label class="field">
                <span>{{ text.notificationMode }}</span>

                <select v-model="globalForm.notification_mode">
                  <option value="global">
                    {{ text.globalMode }}
                  </option>

                  <option value="per_area">
                    {{ text.areaMode }}
                  </option>
                </select>
              </label>

              <div
                v-if="globalForm.notification_mode === 'global'"
                class="notification-settings"
              >
                <div class="info-panel">
                  {{ text.globalNotificationInfo }}
                </div>

                <div class="setting-row">
                  <div class="setting-copy">
                    <strong>{{ text.notificationsEnabled }}</strong>
                  </div>

                  <label class="switch">
                    <input
                      v-model="globalForm.notifications.notifications_enabled"
                      type="checkbox"
                    />
                    <span class="switch-track"></span>
                  </label>
                </div>

                <template
                  v-if="globalForm.notifications.notifications_enabled"
                >
                  <label class="field">
                    <span>{{ text.notificationService }}</span>

                    <select
                      v-model="globalForm.notifications.notification_service"
                    >
                      <option :value="null" disabled>
                        {{ text.chooseService }}
                      </option>

                      <option
                        v-for="service in config.notification_services"
                        :key="service.value"
                        :value="service.value"
                      >
                        {{ service.label }}
                      </option>
                    </select>
                  </label>

                  <div class="notification-options">
                    <label class="checkbox-row">
                      <input
                        v-model="globalForm.notifications.notify_battery_warning"
                        type="checkbox"
                      />
                      <span>{{ text.batteryWarnings }}</span>
                    </label>

                    <label class="checkbox-row">
                      <input
                        v-model="globalForm.notifications.notify_battery_critical"
                        type="checkbox"
                      />
                      <span>{{ text.criticalWarnings }}</span>
                    </label>

                    <label class="checkbox-row">
                      <input
                        v-model="globalForm.notifications.notify_offline"
                        type="checkbox"
                      />
                      <span>{{ text.offlineMessages }}</span>
                    </label>

                    <label class="checkbox-row">
                      <input
                        v-model="globalForm.notifications.notify_recovery"
                        type="checkbox"
                      />
                      <span>{{ text.recoveryMessages }}</span>
                    </label>
                  </div>

                  <button
                    type="button"
                    class="secondary-button"
                    :disabled="saving"
                    @click="testNotification"
                  >
                    {{ text.testNotification }}
                  </button>
                </template>
              </div>

              <div
                v-else
                class="info-panel"
              >
                {{ text.areaNotificationInfo }}
              </div>
            </section>

            <!-- ONE SAVE ACTION FOR ALL GENERAL SETTINGS -->
            <div class="page-actions">
              <button
                type="button"
                class="primary-button"
                :disabled="saving"
                @click="saveGeneralSettings"
              >
                {{ saving ? text.saving : text.save }}
              </button>
            </div>
          </section>

          <!-- INDIVIDUAL INSTANCE SETTINGS -->
          <section
            v-else-if="currentPage === 'instance' && selectedInstance"
            class="view-section"
          >
            <div class="section-heading">
              <div>
                <div class="eyebrow">{{ text.instances }}</div>
                <h1>{{ selectedInstance.title }}</h1>

                <p>
                  {{
                    selectedInstance.is_central
                      ? text.central
                      : selectedInstance.area_name ?? text.noArea
                  }}
                </p>
              </div>
            </div>

            <!-- INDIVIDUAL BATTERY SETTINGS -->
            <section class="content-card">
              <h2>{{ text.individualSettings }}</h2>

              <div
                v-for="setting in [
                  {
                    key: 'warning',
                    title: text.areaBatteryWarning,
                    enabled: areaForm.warningOverride,
                    inheritedValue: selectedInstance.effective.battery_warning,
                  },
                  {
                    key: 'critical',
                    title: text.areaBatteryCritical,
                    enabled: areaForm.criticalOverride,
                    inheritedValue: selectedInstance.effective.battery_critical,
                  },
                  {
                    key: 'availability',
                    title: text.areaAvailability,
                    enabled: areaForm.availabilityOverride,
                    inheritedValue: selectedInstance.effective.monitor_availability,
                  },
                ]"
                :key="setting.key"
                class="instance-setting-block"
              >
                <div class="setting-row">
                  <div class="setting-copy">
                    <strong>{{ setting.title }}</strong>
                    <span>
                      {{
                        setting.enabled
                          ? text.individual
                          : text.inherited
                      }}
                    </span>
                  </div>

                  <label class="switch">
                    <input
                      v-if="setting.key === 'warning'"
                      v-model="areaForm.warningOverride"
                      type="checkbox"
                    />

                    <input
                      v-else-if="setting.key === 'critical'"
                      v-model="areaForm.criticalOverride"
                      type="checkbox"
                    />

                    <input
                      v-else
                      v-model="areaForm.availabilityOverride"
                      type="checkbox"
                    />

                    <span class="switch-track"></span>
                  </label>
                </div>

                <template v-if="setting.enabled">
                  <label
                    v-if="setting.key === 'warning'"
                    class="field compact-field"
                  >
                    <span>{{ text.batteryWarning }}</span>

                    <div class="number-field">
                      <input
                        v-model.number="areaForm.battery_warning"
                        type="number"
                        min="1"
                        max="100"
                      />
                      <span>%</span>
                    </div>
                  </label>

                  <label
                    v-else-if="setting.key === 'critical'"
                    class="field compact-field"
                  >
                    <span>{{ text.batteryCritical }}</span>

                    <div class="number-field">
                      <input
                        v-model.number="areaForm.battery_critical"
                        type="number"
                        min="0"
                        max="100"
                      />
                      <span>%</span>
                    </div>
                  </label>

                  <div
                    v-else
                    class="setting-row nested-setting"
                  >
                    <div class="setting-copy">
                      <strong>{{ text.availability }}</strong>
                    </div>

                    <label class="switch">
                      <input
                        v-model="areaForm.monitor_availability"
                        type="checkbox"
                      />
                      <span class="switch-track"></span>
                    </label>
                  </div>
                </template>

                <div
                  v-else
                  class="inherited-value"
                >
                  {{ text.currentValue }}:
                  <strong>
                    {{
                      setting.key === 'availability'
                        ? (
                            setting.inheritedValue
                              ? text.connected
                              : text.disabled
                          )
                        : `${setting.inheritedValue}%`
                    }}
                  </strong>
                </div>
              </div>
            </section>

            <!-- INDIVIDUAL MODULE SETTINGS -->
            <section class="content-card">
              <h2>{{ text.individualModule }}</h2>

              <div class="setting-row">
                <div class="setting-copy">
                  <strong>{{ text.useGlobalModule }}</strong>
                  <span>{{ text.inherited }}</span>
                </div>

                <label class="switch">
                  <input
                    v-model="areaForm.moduleOverride"
                    type="checkbox"
                  />
                  <span class="switch-track"></span>
                </label>
              </div>

              <div
                v-if="areaForm.moduleOverride"
                class="setting-row nested-setting"
              >
                <div class="setting-copy">
                  <strong>{{ text.enableAreaModule }}</strong>
                </div>

                <label class="switch">
                  <input
                    v-model="areaForm.batteryModuleEnabled"
                    type="checkbox"
                    :disabled="!globalBatteryEnabled"
                  />
                  <span class="switch-track"></span>
                </label>
              </div>

              <div
                v-if="!globalBatteryEnabled"
                class="info-panel"
              >
                {{ text.globallyDisabled }}
              </div>
            </section>

            <!-- INDIVIDUAL NOTIFICATIONS -->
            <section
              v-if="config.global_settings.notification_mode === 'per_area'"
              class="content-card"
            >
              <h2>{{ text.notificationsTitle }}</h2>

              <div class="setting-row">
                <div class="setting-copy">
                  <strong>{{ text.notificationsEnabled }}</strong>
                </div>

                <label class="switch">
                  <input
                    v-model="areaForm.notifications.notifications_enabled"
                    type="checkbox"
                  />
                  <span class="switch-track"></span>
                </label>
              </div>

              <template
                v-if="areaForm.notifications.notifications_enabled"
              >
                <label class="field">
                  <span>{{ text.notificationService }}</span>

                  <select
                    v-model="areaForm.notifications.notification_service"
                  >
                    <option :value="null" disabled>
                      {{ text.chooseService }}
                    </option>

                    <option
                      v-for="service in config.notification_services"
                      :key="service.value"
                      :value="service.value"
                    >
                      {{ service.label }}
                    </option>
                  </select>
                </label>

                <div class="notification-options">
                  <label class="checkbox-row">
                    <input
                      v-model="areaForm.notifications.notify_battery_warning"
                      type="checkbox"
                    />
                    <span>{{ text.batteryWarnings }}</span>
                  </label>

                  <label class="checkbox-row">
                    <input
                      v-model="areaForm.notifications.notify_battery_critical"
                      type="checkbox"
                    />
                    <span>{{ text.criticalWarnings }}</span>
                  </label>

                  <label class="checkbox-row">
                    <input
                      v-model="areaForm.notifications.notify_offline"
                      type="checkbox"
                    />
                    <span>{{ text.offlineMessages }}</span>
                  </label>

                  <label class="checkbox-row">
                    <input
                      v-model="areaForm.notifications.notify_recovery"
                      type="checkbox"
                    />
                    <span>{{ text.recoveryMessages }}</span>
                  </label>
                </div>

                <button
                  type="button"
                  class="secondary-button"
                  :disabled="saving"
                  @click="testNotification"
                >
                  {{ text.testNotification }}
                </button>
              </template>
            </section>

            <div class="page-actions">
              <button
                type="button"
                class="primary-button"
                :disabled="saving"
                @click="saveInstanceSettings"
              >
                {{ saving ? text.saving : text.save }}
              </button>
            </div>
          </section>
        </template>

        <footer class="panel-footer">
          {{ text.footer }}
        </footer>
      </div>
    </section>
  </main>
</template>