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

AreaGuard is currently under active development.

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
- First version of the AreaGuard Compact Card
- Automatic area and sensor discovery for the Compact Card
- Automatic delivery and registration of the Compact Card
- Replacement of a deprecated device registry lookup to improve future Home Assistant compatibility

## Installation

A standard installation through HACS is not yet available.

During development, AreaGuard can be installed manually as a Home Assistant custom integration.

The Compact Card is automatically provided by the integration. No separate installation of the JavaScript file or manual dashboard resource registration is required.

## Planned Development

AreaGuard is being developed incrementally. Additional features and improvements are planned.

Feedback, bug reports, and feature requests are welcome through the [GitHub Issues](https://github.com/Vincento2/AreaGuard/issues) section.