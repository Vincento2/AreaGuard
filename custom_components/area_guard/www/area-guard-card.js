
const CARD_VERSION = "1.2.0";

const CARD_TRANSLATIONS = {
  de: {
    criticalBatteries: "Kritische Batterien",
    warningsPresent: "Warnungen vorhanden",
    devicesOffline: "Geräte offline",
    dataUnavailable: "Daten nicht verfügbar",
    allGood: "Alles in Ordnung",
    batteryMonitoring: "Batterieüberwachung",
    monitoredDevicesOverview: "Alle überwachten Geräte im Überblick",
    devices: "Geräte",
    ok: "OK",
    warnings: "Warnungen",
    critical: "Kritisch",
    unknownArea: "Unbekannter Bereich",
    selectInstance: "Wähle eine AreaGuard-Instanz aus.",
    sensorsDetectedAutomatically: "Die zugehörigen Sensoren werden automatisch erkannt.",
    noInstances: "Es wurden keine aktiven AreaGuard-Instanzen gefunden.",
    area: "Bereich",
  },
  en: {
    criticalBatteries: "Critical batteries",
    warningsPresent: "Warnings detected",
    devicesOffline: "Devices offline",
    dataUnavailable: "Data unavailable",
    allGood: "All good",
    batteryMonitoring: "Battery monitoring",
    monitoredDevicesOverview: "Overview of all monitored devices",
    devices: "Devices",
    ok: "OK",
    warnings: "Warnings",
    critical: "Critical",
    unknownArea: "Unknown area",
    selectInstance: "Select an AreaGuard instance.",
    sensorsDetectedAutomatically: "The associated sensors are detected automatically.",
    noInstances: "No active AreaGuard instances were found.",
    area: "Area",
  },
};

function translate(hass, key) {
  const language = (hass?.locale?.language || hass?.config?.language || "en")
    .toLowerCase()
    .split(/[-_]/)[0];

  const translations = CARD_TRANSLATIONS[language] || CARD_TRANSLATIONS.en;

  return translations[key] || CARD_TRANSLATIONS.en[key] || key;
}

class AreaGuardCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
  }

  static getConfigElement() {
    return document.createElement("area-guard-card-editor");
  }

  static getStubConfig() {
    return {
      area_guard_entry_id: "",
    };
  }

  setConfig(config) {
    this._config = { ...config };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  get hass() {
    return this._hass;
  }

  getCardSize() {
    return 3;
  }

  _getEntryId() {
    if (this._config.area_guard_entry_id) {
      return this._config.area_guard_entry_id;
    }

    // Support existing card configurations.
    const oldEntity = this._hass?.states?.[
      this._config.battery_count
    ];

    return oldEntity?.attributes?.area_guard_entry_id || null;
  }

  _getAreaGuardSensors() {
    const entryId = this._getEntryId();

    if (!entryId || !this._hass) {
      return {};
    }

    const sensors = {};

    Object.values(this._hass.states).forEach((entity) => {
      const attributes = entity.attributes || {};

      if (attributes.area_guard_entry_id !== entryId) {
        return;
      }

      const sensorType = attributes.area_guard_sensor_type;

      if (sensorType) {
        sensors[sensorType] = entity.entity_id;
      }
    });

    return sensors;
  }

  _getSensorValue(entityId) {
    if (!entityId || !this._hass) {
      return null;
    }

    const entity = this._hass.states[entityId];

    if (
      !entity ||
      entity.state === "unavailable" ||
      entity.state === "unknown"
    ) {
      return null;
    }

    const value = Number(entity.state);

    return Number.isFinite(value) ? value : null;
  }

  _formatValue(value) {
    return value === null ? "—" : value;
  }

  _getStatus(warnings, critical, offlineBatteries, offlineDevices) {
    if (critical !== null && critical > 0) {
      return {
        label: translate(this._hass, "criticalBatteries"),
        color: "var(--error-color)",
        icon: "mdi:battery-alert-variant-outline",
      };
    }

    if (warnings !== null && warnings > 0) {
      return {
        label: translate(this._hass, "warningsPresent"),
        color: "var(--warning-color)",
        icon: "mdi:battery-alert",
      };
    }

    if (
      (offlineBatteries !== null && offlineBatteries > 0) ||
      (offlineDevices !== null && offlineDevices > 0)
    ) {
      return {
        label: translate(this._hass, "devicesOffline"),
        color: "var(--warning-color)",
        icon: "mdi:access-point-off",
      };
    }

    if (warnings === null || critical === null) {
      return {
        label: translate(this._hass, "dataUnavailable"),
        color: "var(--secondary-text-color)",
        icon: "mdi:help-circle-outline",
      };
    }

    return {
      label: translate(this._hass, "allGood"),
      color: "var(--success-color)",
      icon: "mdi:check-circle",
    };
  }

  _render() {
    if (!this.shadowRoot || !this._config || !this._hass) {
      return;
    }

    const sensors = this._getAreaGuardSensors();

    const count = this._getSensorValue(sensors.battery_count);
    const warnings = this._getSensorValue(sensors.battery_warnings);
    const critical = this._getSensorValue(sensors.battery_critical);

    const hasOfflineBatteries = Boolean(sensors.offline_batteries);
    const hasOfflineDevices = Boolean(sensors.offline_devices);

    const offlineBatteries = hasOfflineBatteries
      ? this._getSensorValue(sensors.offline_batteries)
      : 0;

    const offlineDevices = hasOfflineDevices
      ? this._getSensorValue(sensors.offline_devices)
      : 0;

    let ok = null;

    if (
      count !== null &&
      warnings !== null &&
      critical !== null &&
      offlineBatteries !== null
    ) {
      ok = Math.max(
        0,
        count - warnings - critical - offlineBatteries
      );
    }

    const status = this._getStatus(
      warnings,
      critical,
      offlineBatteries,
      offlineDevices
    );

    const instanceEntity = Object.values(this._hass.states).find(
      (entity) =>
        entity.attributes?.area_guard_entry_id ===
        this._getEntryId()
    );

    const instanceName =
      instanceEntity?.attributes?.area_guard_instance_name ||
      "AreaGuard";

    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          color: var(--primary-text-color);
        }

        ha-card {
          padding: 18px;
          overflow: hidden;
        }

        .header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 12px;
          margin-bottom: 20px;
        }

        .title {
          font-size: 20px;
          font-weight: 600;
          letter-spacing: -0.3px;
        }

        .status {
          display: flex;
          align-items: center;
          gap: 6px;
          padding: 6px 10px;
          border-radius: 20px;
          background: var(--secondary-background-color);
          color: ${status.color};
          font-size: 12px;
          font-weight: 600;
          white-space: nowrap;
        }

        .status ha-icon {
          --mdc-icon-size: 16px;
        }

        .intro {
          display: flex;
          align-items: center;
          gap: 12px;
          margin-bottom: 18px;
        }

        .intro-icon {
          display: flex;
          align-items: center;
          justify-content: center;
          width: 42px;
          height: 42px;
          border-radius: 12px;
          background: var(--secondary-background-color);
          color: var(--primary-color);
          flex-shrink: 0;
        }

        .intro-icon ha-icon {
          --mdc-icon-size: 25px;
        }

        .intro-title {
          font-size: 15px;
          font-weight: 600;
          margin-bottom: 3px;
        }

        .subtitle {
          color: var(--secondary-text-color);
          font-size: 12px;
        }

        .grid {
          display: grid;
          grid-template-columns: repeat(2, minmax(0, 1fr));
          gap: 10px;
        }

        .tile {
          background: var(--secondary-background-color);
          border-radius: 12px;
          padding: 14px;
          min-width: 0;
        }

        .tile-label {
          color: var(--secondary-text-color);
          font-size: 13px;
          margin-bottom: 8px;
        }

        .tile-value {
          font-size: 27px;
          line-height: 1.1;
          font-weight: 600;
          letter-spacing: -0.5px;
        }

        .tile-icon {
          display: flex;
          align-items: center;
          gap: 7px;
          margin-bottom: 8px;
          color: var(--secondary-text-color);
        }

        .tile-icon ha-icon {
          --mdc-icon-size: 18px;
        }

        .tile-icon span {
          font-size: 13px;
        }

        .value-ok {
          color: var(--success-color);
        }

        .value-warning {
          color: var(--warning-color);
        }

        .value-critical {
          color: var(--error-color);
        }

        @media (max-width: 350px) {
          ha-card {
            padding: 14px;
          }

          .status {
            font-size: 10px;
            padding: 5px 7px;
          }

          .tile {
            padding: 11px;
          }
        }
      </style>

      <ha-card>
        <div class="header">
          <div class="title">${instanceName}</div>

          <div class="status">
            <ha-icon icon="${status.icon}"></ha-icon>
            <span>${status.label}</span>
          </div>
        </div>

        <div class="intro">
          <div class="intro-icon">
            <ha-icon icon="mdi:shield-check"></ha-icon>
          </div>

          <div>
            <div class="intro-title">${translate(this._hass, "batteryMonitoring")}</div>
            <div class="subtitle">
              ${translate(this._hass, "monitoredDevicesOverview")}
            </div>
          </div>
        </div>

        <div class="grid">
          <div class="tile">
            <div class="tile-icon">
              <ha-icon icon="mdi:devices"></ha-icon>
              <span>${translate(this._hass, "devices")}</span>
            </div>
            <div class="tile-value">
              ${this._formatValue(count)}
            </div>
          </div>

          <div class="tile">
            <div class="tile-icon">
              <ha-icon icon="mdi:battery-check"></ha-icon>
              <span>${translate(this._hass, "ok")}</span>
            </div>
            <div class="tile-value value-ok">
              ${this._formatValue(ok)}
            </div>
          </div>

          <div class="tile">
            <div class="tile-icon">
              <ha-icon icon="mdi:battery-alert"></ha-icon>
              <span>${translate(this._hass, "warnings")}</span>
            </div>
            <div class="tile-value value-warning">
              ${this._formatValue(warnings)}
            </div>
          </div>

          <div class="tile">
            <div class="tile-icon">
              <ha-icon icon="mdi:battery-alert-variant-outline"></ha-icon>
              <span>${translate(this._hass, "critical")}</span>
            </div>
            <div class="tile-value value-critical">
              ${this._formatValue(critical)}
            </div>
          </div>
        </div>
      </ha-card>
    `;
  }
}


class AreaGuardCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
  }

  setConfig(config) {
    this._config = { ...config };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _getAreaGuardOptions() {
    if (!this._hass) {
      return [];
    }

    const instances = new Map();

    Object.values(this._hass.states).forEach((entity) => {
      const attributes = entity.attributes || {};
      const entryId = attributes.area_guard_entry_id;

      if (!entryId) {
        return;
      }

      if (!instances.has(entryId)) {
        instances.set(entryId, {
          label:
            attributes.area_guard_area_name ||
            attributes.area_guard_instance_name ||
            translate(this._hass, "unknownArea"),
          instanceName:
            attributes.area_guard_instance_name || "AreaGuard",
        });
      }
    });

    return Array.from(instances.entries())
      .map(([entryId, instance]) => ({
        label: `${instance.label} – ${instance.instanceName}`,
        value: entryId,
      }))
      .sort((a, b) => a.label.localeCompare(b.label, this._hass?.locale?.language || "en"));
  }

  _render() {
    if (!this.shadowRoot || !this._hass) {
      return;
    }

    const options = this._getAreaGuardOptions();

    this.shadowRoot.innerHTML = `
      <style>
        .description {
          color: var(--secondary-text-color);
          font-size: 13px;
          margin-bottom: 12px;
          line-height: 1.5;
        }

        .empty {
          color: var(--secondary-text-color);
          font-size: 13px;
          padding: 12px 0;
        }
      </style>

      <div class="description">
        ${translate(this._hass, "selectInstance")}
        ${translate(this._hass, "sensorsDetectedAutomatically")}
      </div>

      ${
        options.length === 0
          ? `<div class="empty">
               ${translate(this._hass, "noInstances")}
             </div>`
          : `<ha-form></ha-form>`
      }
    `;

    if (options.length === 0) {
      return;
    }

    const form = this.shadowRoot.querySelector("ha-form");

    form.hass = this._hass;
    form.data = this._config;
    form.schema = [
      {
        name: "area_guard_entry_id",
        label: translate(this._hass, "area"),
        required: true,
        selector: {
          select: {
            options,
            mode: "dropdown",
          },
        },
      },
    ];

    form.computeLabel = (schema) => schema.label;

    form.addEventListener("value-changed", (event) => {
      event.stopPropagation();

      this._config = {
        ...event.detail.value,
      };

      this.dispatchEvent(
        new CustomEvent("config-changed", {
          detail: {
            config: this._config,
          },
          bubbles: true,
          composed: true,
        })
      );
    });
  }
}


if (!customElements.get("area-guard-card")) {
  customElements.define("area-guard-card", AreaGuardCard);
}

if (!customElements.get("area-guard-card-editor")) {
  customElements.define(
    "area-guard-card-editor",
    AreaGuardCardEditor
  );
}

window.customCards = window.customCards || [];

window.customCards.push({
  type: "area-guard-card",
  name: "AreaGuard Compact Card",
  description: "Compact battery overview for AreaGuard.",
  preview: true,
});

console.info(
  `%c AREA GUARD CARD %c ${CARD_VERSION} `,
  "color: white; background: #039be5; font-weight: bold;",
  "color: #039be5; background: white; font-weight: bold;"
);
