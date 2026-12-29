# AreaGuard

**A Home Assistant integration for monitoring batteries and device availability by area or centrally.**

AreaGuard helps you keep track of the status of devices in Home Assistant. It automatically discovers battery sensors and combines relevant information in a clear overview. Monitor individual Home Assistant areas independently or use Central Monitoring to keep track of battery devices across your entire Home Assistant installation.

<table>
  <tr>
    <td width="45%" valign="top">

### Table of Contents

- [Features](#features)
- [Configuration](#configuration)
- [Notification Logic](#notification-logic)
- [Installation](#installation)
- [Development Status](#development-status)
- [Feedback and Support](#feedback-and-support)

    </td>
    <td width="55%" valign="top" align="center">

![AreaGuard Compact Card](images/compactcard.png)

    </td>
  </tr>
</table>

## Features

- **Automatic Detection:** Automatically discovers battery sensors based on their assigned Home Assistant area or across the entire installation when using Central Monitoring.
- **Area-Based Monitoring:** Monitor battery devices in individual Home Assistant areas.
- **Central Battery Monitoring:** Monitor battery devices across all Home Assistant areas with a dedicated central instance.
- **Battery Warnings:** Detects devices whose battery level reaches or falls below the configurable warning threshold.
- **Critical Batteries:** Identifies critically low battery levels using a separate threshold.
- **Notifications:** Automatically sends notifications when new warning or critical battery states are detected.
- **Duplicate Prevention:** Notifications are only sent when a device changes its warning status.
- **Persistent Status:** Active warnings are preserved across Home Assistant restarts without triggering duplicate notifications.
- **Test Notifications:** Allows you to verify the selected notification service and provides clear feedback when notifications are disabled or no service is configured.
- **Offline Detection:** Detects unavailable battery sensors and completely offline devices.
- **Flexible Configuration:** Area, display name, battery thresholds, and notification settings can be configured individually.
- **Optional Monitoring:** Device availability monitoring can be disabled if not required.
- **Compact Card:** Provides a compact overview of battery monitoring directly in the Home Assistant dashboard.
- **Detailed Card View:** Displays monitored battery devices, their battery levels, and their current status.
- **Battery-Level Sorting:** Sorts devices in the detailed card view by battery level, with the lowest levels displayed first.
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
- Configure offline and recovery notification preferences
- Send a test notification

Central Monitoring focuses exclusively on battery monitoring and does not provide an area Health Score.

## Notification Logic

AreaGuard distinguishes between three battery states:

- **Normal:** Battery level is above the warning threshold.
- **Warning:** Battery level is between the warning and critical thresholds, including the warning threshold.
- **Critical:** Battery level reaches or falls below the critical threshold.

With the default thresholds of 25% and 10%:

- Above 25%: Normal
- Above 10% up to and including 25%: Warning
- 10% or below: Critical

A notification is only triggered when a device enters a new warning state. Further changes within the same state do not generate additional notifications.

When the battery level recovers, the warning state is reset. If the battery level drops again, a new notification can be triggered.

## Installation

AreaGuard is available through HACS as a custom repository.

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

AreaGuard **v0.1.0** is the first stable release.

The integration has been tested in a Home Assistant environment, including installation through HACS as a custom repository.

Both Home Assistant (Hassfest) and HACS validation checks pass successfully.

### Implemented Features

- Setup through the Home Assistant configuration flow
- Individual area-based monitoring
- Central battery monitoring across all Home Assistant areas
- Configurable battery thresholds
- Separate tracking of warning and critical battery levels
- Detection of unavailable battery sensors and devices
- Automatic updates when entity states or area assignments change
- Options flow for modifying settings after setup
- Area-specific and central notification settings
- Automatic warning and critical battery notifications
- Duplicate notification prevention
- Persistent warning states across Home Assistant restarts
- Test notification functionality and error handling
- AreaGuard Compact Card
- Detailed device list in the Compact Card
- Battery-level sorting in the detailed card view
- Automatic area and sensor discovery for the Compact Card
- Automatic delivery and registration of the Compact Card
- German and English interface translations
- Replacement of a deprecated device registry lookup to improve future Home Assistant compatibility

## Feedback and Support

Feedback, bug reports and feature requests are welcome through the [GitHub Issues](https://github.com/Vincento2/AreaGuard/issues) section.