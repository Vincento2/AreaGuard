# AreaGuard

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Vincento2&repository=AreaGuard&category=integration)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.11%2B-18BCF2.svg?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![Version](https://img.shields.io/github/manifest-json/v/Vincento2/AreaGuard?filename=custom_components%2Farea_guard%2Fmanifest.json)](https://github.com/Vincento2/AreaGuard/releases)
[![Languages](https://img.shields.io/badge/languages-English%20%7C%20German-2E9E6B.svg)](custom_components/area_guard/translations)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**AreaGuard is a Home Assistant integration for monitoring battery levels and device availability across your smart home.**

Monitor individual areas or use Central Monitoring to keep track of battery devices throughout your entire Home Assistant installation.

![AreaGuard Compact Card](images/compactcard.png)

## Features

- **Area-Based Monitoring:** Monitor battery levels and device availability in individual Home Assistant areas.
- **Central Monitoring:** Get a combined overview of battery devices across your entire installation.
- **Battery Monitoring:** Configurable warning and critical thresholds help identify batteries that need attention.
- **Device Availability:** Detect unavailable battery sensors and devices.
- **Notifications:** Receive optional notifications for battery warnings, critical levels, outages and recovery.
- **Compact Card:** View battery information directly in your Home Assistant dashboard, including a detailed device list.

## Installation

AreaGuard is available in the official Home Assistant Marketplace.

1. Open the Marketplace using the badge at the top of this page.
2. Select AreaGuard and install the integration.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration**.
5. Search for **AreaGuard** and complete the setup.

### Requirements

- Home Assistant 2026.11.0 or newer

The AreaGuard Compact Card is included and registered automatically. No manual frontend resource configuration is required.

## Getting Started

After installing AreaGuard, follow these steps to get started:

1. **Add an instance:** Open Settings → Devices & services → Add integration and select AreaGuard.
2. **Choose a monitoring mode:** Select an individual Home Assistant area or Central Monitoring to monitor battery devices across your entire installation.
3. **Configure your preferences:** Set battery thresholds, availability monitoring and notification preferences.

Once configured, AreaGuard automatically discovers the relevant battery sensors and starts monitoring them.

Add the AreaGuard Compact Card to your dashboard to get a quick overview of your monitored devices and battery levels.

## Configuration

During setup, you can configure:

- Monitoring mode: individual area or central monitoring
- Battery warning and critical thresholds
- Device availability monitoring
- Notification service and notification preferences

Settings can be changed later through the integration options.

## Feedback & Support

Found a bug or have an idea for a new feature?

- [Report a bug](https://github.com/Vincento2/AreaGuard/issues)
- [Request a feature](https://github.com/Vincento2/AreaGuard/issues)

## License

AreaGuard is released under the [MIT License](LICENSE).