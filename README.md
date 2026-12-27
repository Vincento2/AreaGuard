# AreaGuard

**A Home Assistant integration for monitoring batteries and device availability by area.**

AreaGuard helps you keep track of the status of devices in Home Assistant. Instead of manually checking individual battery sensors, AreaGuard combines relevant information for a selected Home Assistant area in one place.

## Features

- **Automatic Detection:** Automatically discovers battery sensors based on their assigned Home Assistant area.
- **Battery Warnings:** Detects devices whose battery level reaches or falls below the configurable warning threshold.
- **Critical Batteries:** Identifies critically low battery levels using a separate threshold.
- **Notifications:** Automatically sends notifications when new warning or critical battery states are detected.
- **Duplicate Prevention:** Notifications are only sent when a device changes its warning status.
- **Persistent Status:** Active warnings are preserved across Home Assistant restarts without triggering duplicate notifications.
- **Test Notifications:** Allows you to verify the selected notification service.
- **Offline Detection:** Detects unavailable battery sensors and completely offline devices.
- **Flexible Configuration:** Area, display name, and battery thresholds can be configured individually.
- **Optional Monitoring:** Device availability monitoring can be disabled if not required.
- **Compact Card:** Provides a compact overview of battery monitoring directly in the Home Assistant dashboard.
- **Automatic Area Selection:** Select an existing AreaGuard instance when configuring the card.
- **Automatic Sensor Discovery:** Automatically identifies the required sensors using their metadata.
- **Automatic Card Registration:** The Compact Card is provided and registered by the integration itself. Manual resource registration is not required.

## Configuration

During setup, the following options can be configured:

- Monitored Home Assistant area
- Custom instance name
- Battery warning threshold (default: 25%)
- Critical battery threshold (default: 10%)
- Enable or disable device availability monitoring

Notification settings can be configured separately for each AreaGuard instance:

- Enable or disable notifications
- Select the notification service
- Enable regular battery warnings
- Enable critical battery warnings
- Send a test notification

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

## Development Status

AreaGuard is currently available as a public beta.

The integration has been tested in a production Home Assistant environment, including installation through HACS as a custom repository.

Both Home Assistant (Hassfest) and HACS validation checks pass successfully.

### Implemented Features

- Setup through the Home Assistant configuration flow
- Automatic battery sensor discovery
- Area-based monitoring
- Configurable battery thresholds
- Separate tracking of warning and critical battery levels
- Detection of unavailable battery sensors and devices
- Automatic updates when entity states or area assignments change
- Options flow for modifying settings after setup
- Area-specific notification settings
- Automatic warning and critical battery notifications
- Duplicate notification prevention
- Persistent warning states across Home Assistant restarts
- Test notification functionality
- AreaGuard Compact Card
- Automatic area and sensor discovery for the Compact Card
- Automatic delivery and registration of the Compact Card
- German and English interface translations
- Replacement of a deprecated device registry lookup to improve future Home Assistant compatibility

## Installation

AreaGuard is currently available through HACS as a custom repository.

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

## Planned Development

AreaGuard is being developed incrementally. Further improvements, additional features and compatibility enhancements are planned.

Feedback, bug reports and feature requests are welcome through the [GitHub Issues](https://github.com/Vincento2/AreaGuard/issues) section.