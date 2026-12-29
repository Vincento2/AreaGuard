
const CARD_VERSION = "1.3.3";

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
    noArea: "Ohne Bereich",
    selectInstance: "Wähle eine AreaGuard-Instanz aus.",
    sensorsDetectedAutomatically: "Die zugehörigen Sensoren werden automatisch erkannt.",
    noInstances: "Es wurden keine aktiven AreaGuard-Instanzen gefunden.",
    area: "Bereich",
    detailsTitle: "Geräteübersicht",
    detailsDescription: "Zusammenfassung und überwachte Geräte dieses Bereichs.",
    devicesHeading: "Überwachte Geräte",
    noBatteryDevices: "Keine Batteriegeräte gefunden.",
    unknownDevice: "Unbekanntes Gerät",
    statusOk: "In Ordnung",
    statusWarning: "Warnung",
    statusCritical: "Kritisch",
    statusUnavailable: "Nicht verfügbar",
    statusUnknown: "Unbekannt",
    batteryLevel: "Batteriestand",
    close: "Schließen",
    configurationError: "Konfigurationsfehler",
    areaNotFound: "Bereich nicht gefunden",
    areaMissingDescription: "Der überwachte Home-Assistant-Bereich wurde gelöscht oder ist nicht mehr verfügbar.",
    areaMissingHint: "Die Überwachung ist derzeit nicht möglich. Weise dieser AreaGuard-Instanz in den Integrationseinstellungen einen neuen Bereich zu oder entferne sie.",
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
    noArea: "No area",
    selectInstance: "Select an AreaGuard instance.",
    sensorsDetectedAutomatically: "The associated sensors are detected automatically.",
    noInstances: "No active AreaGuard instances were found.",
    area: "Area",
    detailsTitle: "Device overview",
    detailsDescription: "Summary and monitored devices in this area.",
    devicesHeading: "Monitored devices",
    noBatteryDevices: "No battery devices found.",
    unknownDevice: "Unknown device",
    statusOk: "OK",
    statusWarning: "Warning",
    statusCritical: "Critical",
    statusUnavailable: "Unavailable",
    statusUnknown: "Unknown",
    batteryLevel: "Battery level",
    close: "Close",
    configurationError: "Configuration error",
    areaNotFound: "Area not found",
    areaMissingDescription: "The monitored Home Assistant area has been deleted or is no longer available.",
    areaMissingHint: "Monitoring is currently unavailable. Assign a new area to this AreaGuard instance in the integration settings or remove the instance.",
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
    this._dialogOpen = false;

    this.shadowRoot.addEventListener("click", (event) => {
      const path = event.composedPath();

      const closeButton = path.find(
        (element) =>
          element instanceof HTMLElement &&
          element.classList?.contains("dialog-close")
      );

      if (closeButton) {
        this._closeDialog();
        return;
      }

      const dialog = this.shadowRoot.querySelector(".details-dialog");

      if (event.target === dialog) {
        this._closeDialog();
        return;
      }

      const card = path.find(
        (element) =>
          element instanceof HTMLElement &&
          element.classList?.contains("ag-card")
      );

      if (card) {
        this._openDialog();
      }
    });

    this.shadowRoot.addEventListener("keydown", (event) => {
      const card = event.composedPath().find(
        (element) =>
          element instanceof HTMLElement &&
          element.classList?.contains("ag-card")
      );

      if (
        card &&
        (event.key === "Enter" || event.key === " ")
      ) {
        event.preventDefault();
        this._openDialog();
      }
    });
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

  _escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    })[character]);
  }

  _getBatteryDeviceStatus(status) {
    const statusMap = {
      ok: {
        label: translate(this._hass, "statusOk"),
        className: "device-status-ok",
      },
      warning: {
        label: translate(this._hass, "statusWarning"),
        className: "device-status-warning",
      },
      critical: {
        label: translate(this._hass, "statusCritical"),
        className: "device-status-critical",
      },
      unavailable: {
        label: translate(this._hass, "statusUnavailable"),
        className: "device-status-unavailable",
      },
      unknown: {
        label: translate(this._hass, "statusUnknown"),
        className: "device-status-unknown",
      },
    };

    return statusMap[status] || statusMap.unknown;
  }

  _getSortableBatteryLevel(device) {
    if (
      device.battery_level === null ||
      device.battery_level === undefined ||
      device.battery_level === "" ||
      device.status === "unavailable" ||
      device.status === "unknown"
    ) {
      return null;
    }

    const level = Number(device.battery_level);

    return Number.isFinite(level) ? level : null;
  }

  _sortBatteryDevices(devices) {
    return [...devices].sort((a, b) => {
      const levelA = this._getSortableBatteryLevel(a);
      const levelB = this._getSortableBatteryLevel(b);

      if (levelA === null && levelB === null) {
        return 0;
      }

      if (levelA === null) {
        return 1;
      }

      if (levelB === null) {
        return -1;
      }

      return levelA - levelB;
    });
  }

  _renderBatteryDevice(device) {
    const name = this._escapeHtml(
      device.name ||
      device.entity_name ||
      device.entity_id ||
      translate(this._hass, "unknownDevice")
    );

    const entityId = this._escapeHtml(device.entity_id || "");
    const status = this._getBatteryDeviceStatus(device.status);

    const hasBatteryLevel =
      device.battery_level !== null &&
      device.battery_level !== undefined &&
      device.battery_level !== "" &&
      device.status !== "unavailable" &&
      device.status !== "unknown";

    const batteryLevel = hasBatteryLevel
      ? `${this._escapeHtml(device.battery_level)}${this._escapeHtml(device.unit || "%")}`
      : "—";

    return `
      <div class="device-row">
        <div class="device-info">
          <div class="device-name">${name}</div>
          <div class="device-entity">${entityId}</div>
        </div>

        <div class="device-right">
          <div class="device-level">${batteryLevel}</div>
          <div class="device-status ${status.className}">
            ${status.label}
          </div>
        </div>
      </div>
    `;
  }

  _renderBatteryDevices(devices, isCentral = false) {
    if (!devices.length) {
      return `
        <div class="devices-empty">
          ${translate(this._hass, "noBatteryDevices")}
        </div>
      `;
    }

    // Normale Raum-Instanzen behalten ihre bisherige Darstellung.
    if (!isCentral) {
      return this._sortBatteryDevices(devices)
        .map((device) => this._renderBatteryDevice(device))
        .join("");
    }

    // Central: Geräte nach ihrem tatsächlichen HA-Bereich gruppieren.
    const groups = new Map();

    devices.forEach((device) => {
      const areaId = device.area_id || null;
      const areaName = device.area_name || null;

      const groupKey = areaId || "__no_area__";
      const groupName = areaName || translate(this._hass, "noArea");

      if (!groups.has(groupKey)) {
        groups.set(groupKey, {
          name: groupName,
          devices: [],
        });
      }

      groups.get(groupKey).devices.push(device);
    });

    const sortedGroups = [...groups.entries()].sort((a, b) => {
      if (a[0] === "__no_area__") {
        return 1;
      }

      if (b[0] === "__no_area__") {
        return -1;
      }

      return a[1].name.localeCompare(
        b[1].name,
        this._hass?.locale?.language || "en"
      );
    });

    return sortedGroups.map(([, group]) => `
      <div class="device-area-group">
        <div class="device-area-heading">
          ${this._escapeHtml(group.name)}
        </div>

        ${this._sortBatteryDevices(group.devices)
          .map((device) => this._renderBatteryDevice(device))
          .join("")}
      </div>
    `).join("");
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

  _renderDialogSummary(instanceName, status, count, ok, warnings, critical) {
    return `
      <div class="summary-card">
        <div class="header">
          <div class="title">${this._escapeHtml(instanceName)}</div>

          <div class="status" style="color: ${status.color}">
            <ha-icon icon="${status.icon}"></ha-icon>
            <span>${status.label}</span>
          </div>
        </div>

        <div class="intro">
          <div class="intro-icon">
            <ha-icon icon="mdi:shield-check"></ha-icon>
          </div>

          <div>
            <div class="intro-title">
              ${translate(this._hass, "batteryMonitoring")}
            </div>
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
      </div>
    `;
  }

  _renderDialogContent(
    instanceName,
    status,
    count,
    ok,
    warnings,
    critical,
    batteryDevices,
    isCentral
  ) {
    return `
      ${this._renderDialogSummary(
        instanceName,
        status,
        count,
        ok,
        warnings,
        critical
      )}

      <div class="devices-section">
        <div class="devices-heading">
          ${translate(this._hass, "devicesHeading")}
        </div>

        ${this._renderBatteryDevices(batteryDevices, isCentral)}
      </div>
    `;
  }

  _openDialog() {
    const dialog = this.shadowRoot.querySelector(".details-dialog");

    if (!dialog || dialog.open) {
      return;
    }

    this._dialogOpen = true;
    dialog.showModal();
  }

  _closeDialog() {
    const dialog = this.shadowRoot.querySelector(".details-dialog");

    this._dialogOpen = false;

    if (dialog?.open) {
      dialog.close();
    }
  }

  _ensureStructure() {
    if (this.shadowRoot.querySelector(".card-root")) {
      return;
    }

    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          color: var(--primary-text-color);
        }

        .ag-card {
          cursor: pointer;
          outline: none;
        }

        .ag-card:focus-visible {
          outline: 2px solid var(--primary-color);
          outline-offset: 3px;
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
          font-size: 12px;
          font-weight: 600;
          white-space: nowrap;
        }

        .status ha-icon {
          --mdc-icon-size: 16px;
        }

        ha-card {
          padding: 18px;
          overflow: hidden;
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

        .area-error-card {
          border: 1px solid var(--error-color);
        }

        .area-error-header {
          display: flex;
          align-items: center;
          gap: 12px;
          margin-bottom: 18px;
        }

        .area-error-icon {
          display: flex;
          align-items: center;
          justify-content: center;
          width: 46px;
          height: 46px;
          flex-shrink: 0;
          border-radius: 14px;
          background: var(--error-color);
          color: white;
        }

        .area-error-icon ha-icon {
          --mdc-icon-size: 27px;
        }

        .area-error-label {
          color: var(--error-color);
          font-size: 12px;
          font-weight: 700;
          text-transform: uppercase;
          letter-spacing: 0.6px;
          margin-bottom: 4px;
        }

        .area-error-title {
          font-size: 19px;
          font-weight: 600;
        }

        .area-error-description {
          color: var(--primary-text-color);
          font-size: 14px;
          line-height: 1.5;
          margin-bottom: 12px;
        }

        .area-error-hint {
          color: var(--secondary-text-color);
          font-size: 13px;
          line-height: 1.5;
        }

        .details-dialog {
          width: min(560px, calc(100vw - 32px));
          max-width: 560px;
          max-height: min(80vh, 760px);
          padding: 0;
          border: 1px solid var(--divider-color);
          border-radius: 18px;
          background: var(--card-background-color, var(--ha-card-background, var(--primary-background-color)));
          color: var(--primary-text-color);
          box-shadow: var(--ha-dialog-box-shadow, 0 12px 40px rgba(0, 0, 0, 0.3));
          overflow: hidden;
        }

        .details-dialog::backdrop {
          background: rgba(0, 0, 0, 0.55);
          backdrop-filter: blur(2px);
        }

        .dialog-inner {
          display: flex;
          flex-direction: column;
          max-height: min(80vh, 760px);
        }

        .dialog-header {
          display: flex;
          justify-content: space-between;
          align-items: flex-start;
          gap: 16px;
          padding: 22px 22px 16px;
          border-bottom: 1px solid var(--divider-color);
        }

        .dialog-title {
          font-size: 20px;
          font-weight: 600;
        }

        .dialog-subtitle {
          margin-top: 5px;
          color: var(--secondary-text-color);
          font-size: 13px;
        }

        .dialog-close {
          display: flex;
          align-items: center;
          justify-content: center;
          width: 40px;
          height: 40px;
          flex-shrink: 0;
          border: 0;
          border-radius: 50%;
          background: var(--secondary-background-color);
          color: var(--primary-text-color);
          cursor: pointer;
        }

        .dialog-close ha-icon {
          --mdc-icon-size: 20px;
        }

        .dialog-body {
          padding: 18px 22px 20px;
          overflow-y: auto;
        }

        .summary-card {
          padding-bottom: 20px;
          border-bottom: 1px solid var(--divider-color);
        }

        .summary-card .header {
          margin-bottom: 20px;
        }

        .summary-card .title {
          font-size: 18px;
        }

        .devices-section {
          padding-top: 20px;
        }

        .devices-heading {
          margin-bottom: 4px;
          font-size: 16px;
          font-weight: 600;
        }

        .device-area-group {
          margin-top: 18px;
        }

        .device-area-heading {
          padding: 0 0 9px;
          margin-bottom: 2px;
          border-bottom: 1px solid var(--divider-color);
          color: var(--primary-text-color);
          font-size: 14px;
          font-weight: 700;
        }

        .device-row {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          padding: 15px 0;
          border-bottom: 1px solid var(--divider-color);
        }

        .device-row:last-child {
          border-bottom: 0;
        }

        .device-info {
          min-width: 0;
          flex: 1;
        }

        .device-name {
          font-size: 14px;
          font-weight: 500;
          overflow-wrap: anywhere;
        }

        .device-entity {
          margin-top: 4px;
          color: var(--secondary-text-color);
          font-size: 11px;
          overflow-wrap: anywhere;
        }

        .device-right {
          display: flex;
          flex-direction: column;
          align-items: flex-end;
          gap: 5px;
          flex-shrink: 0;
        }

        .device-level {
          font-size: 16px;
          font-weight: 600;
          font-variant-numeric: tabular-nums;
        }

        .device-status {
          padding: 4px 8px;
          border-radius: 10px;
          background: var(--secondary-background-color);
          font-size: 11px;
          font-weight: 600;
          white-space: nowrap;
        }

        .device-status-ok {
          color: var(--success-color);
        }

        .device-status-warning {
          color: var(--warning-color);
        }

        .device-status-critical {
          color: var(--error-color);
        }

        .device-status-unavailable,
        .device-status-unknown {
          color: var(--secondary-text-color);
        }

        .devices-empty {
          padding: 22px 0;
          color: var(--secondary-text-color);
          font-size: 13px;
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

          .dialog-header {
            padding: 16px;
          }

          .dialog-body {
            padding: 14px 16px 16px;
          }
        }
      </style>

      <div class="card-root"></div>

      <dialog class="details-dialog">
        <div class="dialog-inner">
          <div class="dialog-header">
            <div>
              <div class="dialog-title"></div>
              <div class="dialog-subtitle"></div>
            </div>

            <button
              class="dialog-close"
              type="button"
              aria-label="${translate(this._hass, "close")}"
              title="${translate(this._hass, "close")}"
            >
              <ha-icon icon="mdi:close"></ha-icon>
            </button>
          </div>

          <div class="dialog-body"></div>
        </div>
      </dialog>
    `;

    const dialog = this.shadowRoot.querySelector(".details-dialog");

    dialog.addEventListener("close", () => {
      this._dialogOpen = false;
    });
  }

  _renderAreaError(instanceName) {
    return `
      <ha-card class="area-error-card">
        <div class="area-error-header">
          <div class="area-error-icon">
            <ha-icon icon="mdi:alert-circle-outline"></ha-icon>
          </div>

          <div>
            <div class="area-error-label">
              ${translate(this._hass, "configurationError")}
            </div>

            <div class="area-error-title">
              ${translate(this._hass, "areaNotFound")}
            </div>
          </div>
        </div>

        <div class="area-error-description">
          ${translate(this._hass, "areaMissingDescription")}
        </div>

        <div class="area-error-hint">
          ${translate(this._hass, "areaMissingHint")}
        </div>
      </ha-card>
    `;
  }

  _render() {
    if (!this.shadowRoot || !this._config || !this._hass) {
      return;
    }

    this._ensureStructure();

    const sensors = this._getAreaGuardSensors();

    const batteryCountEntity = sensors.battery_count
      ? this._hass.states[sensors.battery_count]
      : null;

    const instanceEntity = Object.values(this._hass.states).find(
      (entity) =>
        entity.attributes?.area_guard_entry_id === this._getEntryId()
    );

    const metadataEntity = batteryCountEntity || instanceEntity;
    const metadata = metadataEntity?.attributes || {};

    const instanceName =
      metadata.area_guard_instance_name || "AreaGuard";

    const isCentral = metadata.area_guard_is_central === true;
    const areaId = metadata.area_guard_area_id;
    const areaName = metadata.area_guard_area_name;

    // Central-Instanzen benötigen keinen Bereich.
    // Bei normalen Instanzen bedeutet eine fehlende Bereichs-ID
    // oder ein fehlender Bereichsname einen Konfigurationsfehler.
    const areaMissing =
      !isCentral &&
      (!areaId || !areaName);

    const cardRoot = this.shadowRoot.querySelector(".card-root");

    if (areaMissing) {
      this._closeDialog();
      cardRoot.innerHTML = this._renderAreaError(instanceName);
      return;
    }

    const count = this._getSensorValue(sensors.battery_count);
    const warnings = this._getSensorValue(sensors.battery_warnings);
    const critical = this._getSensorValue(sensors.battery_critical);

    const batteryDevices = Array.isArray(
      batteryCountEntity?.attributes?.area_guard_batteries
    )
      ? batteryCountEntity.attributes.area_guard_batteries
      : [];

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

    // Die Compact Card außerhalb des Dialogs bleibt unverändert.
    cardRoot.innerHTML = `
      <ha-card
        class="ag-card"
        tabindex="0"
        role="button"
        aria-label="${this._escapeHtml(instanceName)} – ${this._escapeHtml(translate(this._hass, "detailsTitle"))}"
      >
        <div class="header">
          <div class="title">${this._escapeHtml(instanceName)}</div>

          <div class="status" style="color: ${status.color}">
            <ha-icon icon="${status.icon}"></ha-icon>
            <span>${status.label}</span>
          </div>
        </div>

        <div class="intro">
          <div class="intro-icon">
            <ha-icon icon="mdi:shield-check"></ha-icon>
          </div>

          <div>
            <div class="intro-title">
              ${translate(this._hass, "batteryMonitoring")}
            </div>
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

    const dialog = this.shadowRoot.querySelector(".details-dialog");

    dialog.querySelector(".dialog-title").textContent =
      `${instanceName} – ${translate(this._hass, "detailsTitle")}`;

    dialog.querySelector(".dialog-subtitle").textContent =
      translate(this._hass, "detailsDescription");

    dialog.querySelector(".dialog-body").innerHTML =
      this._renderDialogContent(
        instanceName,
        status,
        count,
        ok,
        warnings,
        critical,
        batteryDevices,
        isCentral
      );

    if (this._dialogOpen && !dialog.open) {
      dialog.showModal();
    }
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
      .sort((a, b) =>
        a.label.localeCompare(
          b.label,
          this._hass?.locale?.language || "en"
        )
      );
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
