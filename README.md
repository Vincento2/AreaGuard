# AreaGuard

**A Home Assistant integration for monitoring batteries and device availability by area or centrally.**

AreaGuard helps you keep track of the status of devices in Home Assistant. It automatically discovers battery sensors and combines relevant information in a clear overview. Monitor individual Home Assistant areas independently or use Central Monitoring to keep track of battery devices across your entire Home Assistant installation.

![AreaGuard Compact Card](images/compactcard.png)

## Table of Contents

- [Features](#features)
- [Configuration](#configuration)
- [Notification Logic](#notification-logic)
- [Installation](#installation)
- [Development Status](#development-status)
- [Feedback and Support](#feedback-and-support)

## Features

- **Automatic Detection:** Automatically discovers battery sensors based on their assigned Home Assistant area or across the entire installation when using Central Monitoring.
- **Area-Based Monitoring:** Monitor battery devices in individual Home Assistant areas.
- **Central Battery Monitoring:** Monitor battery devices across all Home Assistant areas with a dedicated central instance.
- **Battery Warnings:** Detects devices whose battery level reaches or falls below the configurable warning threshold.
- **Critical Batteries:** Identifies critically low battery levels using a separate threshold.
- **Offline Detection:** Detects unavailable battery sensors and devices whose enabled entity siblings are all unavailable.
- **Recovery Detection:** Detects when devices become available again as soon as at least one enabled sibling entity has a state other than `unavailable`. An `unknown` state does not block device recovery.
- **Battery Recovery Notifications:** Can notify when a battery warning or critical state returns to the normal range. Battery recovery notifications are independent of device availability monitoring.
- **Flexible Notifications:** Configure battery warning, critical battery, offline, and recovery notifications independently.
- **Localized Notifications:** Notification titles and messages are available in German and English and follow the Home Assistant system language.
- **Duplicate Prevention:** Notifications are only sent when a monitored entity or device enters a new status.
- **Notification Retry:** Failed notification deliveries are not marked as completed and can be retried on a later coordinator update.
- **Accurate Card Statistics:** Only battery sensors with a valid normal (`ok`) status are counted as healthy; unknown and unavailable sensors are excluded.
- **Persistent Status:** Active warning and offline states are preserved across Home Assistant restarts to prevent duplicate notifications.
- **Test Notifications:** Allows you to verify the selected notification service and provides clear feedback when notifications are disabled or no service is configured.
- **Event-Driven Updates:** Uses a shared data coordinator to process relevant state and registry changes without periodic polling.
- **Centralized Calculations:** Battery levels, warning states, critical states, and device availability are calculated once and shared with sensors and notifications.
- **Compact Card:** Provides a compact overview of battery monitoring directly in the Home Assistant dashboard.
- **Detailed Card View:** Displays monitored battery sensors, their battery levels, and their current status.
- **Battery-Level Sorting:** Sorts battery sensors in the detailed card view by battery level, with the lowest levels displayed first.
- **Central Area Grouping:** Groups battery sensors by their assigned Home Assistant areas in the Central Card. Sensors without an assigned area are listed separately.
- **Automatic Area Selection:** Select an existing AreaGuard instance when configuring the card.
- **Automatic Sensor Discovery:** Automatically identifies the required sensors using their metadata.
- **Automatic Card Registration:** The Compact Card is provided and registered by the integration itself. Manual resource registration is not required.

## Configuration

During setup, the following options can be configured:

- Monitoring mode: individual area or central battery monitoring
- Monitored Home Assistant area (area-based monitoring only)
- Custom instance name
- Battery warning threshold (default: 25%)
- Critical battery threshold (default: 10%)
- Enable or disable device availability monitoring
- Notification settings

Notification settings can be configured separately for each AreaGuard instance:

- Enable or disable notifications
- Select the notification service
- Enable regular battery warnings
- Enable critical battery warnings
- Enable offline notifications
- Enable recovery notifications for devices and battery levels
- Send a test notification

The Compact Card follows the Home Assistant user's interface language. Backend notification messages follow the Home Assistant system language. German and English are supported.

Central Monitoring focuses exclusively on battery monitoring and does not provide an area Health Score. Health Score functionality is planned for a future release.

## Notification Logic

AreaGuard distinguishes between three battery states:

- **Normal:** Battery level is above the warning threshold.
- **Warning:** Battery level is above the critical threshold and at or below the warning threshold.
- **Critical:** Battery level is at or below the critical threshold.

With the default thresholds of 25% and 10%:

- Above 25%: Normal
- Above 10% up to and including 25%: Warning
- 10% or below: Critical

A notification is triggered when a battery entity enters a new warning or critical state. Repeated updates within the same state do not generate additional notifications.

If a battery changes from warning to critical, the new critical state can trigger a notification. When the battery returns to a normal level, its active warning state is reset and a battery recovery notification can be sent.

### Device Availability

AreaGuard distinguishes between unavailable battery sensors and completely unavailable devices.

For devices with multiple enabled entities, a device is considered offline only when all of its registered enabled entities are unavailable. Standalone battery entities without an associated device are monitored individually.

A device is considered recovered when at least one of its enabled entities has a state other than `unavailable`. An entity remaining in the `unknown` state does not prevent recovery. A subsequent outage can therefore be detected normally.

Offline and device recovery notifications can be enabled or disabled independently. Battery recovery notifications use the recovery notification setting but do not require device availability monitoring to be enabled.

Active notification states are stored persistently. During startup, AreaGuard retains previously stored states while relevant entities are still initializing. This prevents duplicate notifications when Home Assistant restarts and allows recovered devices to be synchronized without sending a startup notification.

## Installation

AreaGuard is available through HACS as a custom repository.

### Requirements

- Home Assistant 2026.11.0 or newer
- HACS

### Install via HACS

1. Open HACS in Home Assistant.
2. Open the three-dot menu.
3. Select **Custom repositories**.
4. Add the following repository URL:

   `https://github.com/Vincento2/AreaGuard`

5. Select **Integration** as the category.
6. Click **Add**.
7. Search for AreaGuard and install it.
8. Restart Home Assistant and add AreaGuard through the integration setup.

**Note:** Official inclusion in the HACS default repository list is still pending.

The AreaGuard Compact Card is automatically provided and registered by the integration. No separate installation of the JavaScript file or manual dashboard resource registration is required.

## Development Status

AreaGuard **v0.1.3** is the latest stable release.

This release contains bug fixes for notification reliability, configuration validation, and Home Assistant compatibility.

### v0.1.3 Fixes

- Corrected notification queue handling for device and battery recovery events.
- Failed notification deliveries restore the previous status and can be retried on a later coordinator update.
- Enforced that the critical battery threshold must be lower than the warning threshold during setup and option changes.
- Replaced a deprecated Home Assistant device registry lookup.

### Implemented Features

- Setup through the Home Assistant configuration flow
- Individual area-based monitoring
- Central battery monitoring across all Home Assistant areas
- Configurable battery thresholds
- Separate tracking of warning and critical battery levels
- Detection of unavailable battery sensors and devices
- Automatic updates when relevant entity states or registry assignments change
- Shared event-driven data coordinator
- Centralized battery and device availability calculations
- Optimized monitoring of battery entities and their device siblings
- Managed listener lifecycle and cleanup
- Options flow for modifying settings after setup
- Area-specific and central notification settings
- Automatic battery warning and critical battery notifications
- Offline and recovery notifications
- Separate device and battery recovery messages
- Duplicate notification prevention
- Persistent warning and availability states across Home Assistant restarts
- Test notification functionality and error handling
- AreaGuard Compact Card
- Detailed battery sensor list in the Compact Card
- Battery-level sorting in the detailed card view
- Central battery grouping by Home Assistant area
- Automatic area and sensor discovery for the Compact Card
- Automatic delivery and registration of the Compact Card
- German and English interface and notification translations

### Planned Features

- Area-based Health Scores
- Central overall Health Score
- Dedicated AreaGuard dashboard
- Additional AreaGuard monitoring features

## Feedback and Support

Feedback, bug reports and feature requests are welcome through the [GitHub Issues](https://github.com/Vincento2/AreaGuard/issues) section.