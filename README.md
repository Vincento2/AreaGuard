# AreaGuard

**Eine Home-Assistant-Integration zur Überwachung von Batterien und Geräten nach Bereichen.**

AreaGuard hilft dabei, den Überblick über den Zustand von Geräten in Home Assistant zu behalten. Statt einzelne Batteriesensoren manuell kontrollieren zu müssen, fasst AreaGuard relevante Informationen für einen ausgewählten Bereich zusammen.

## Funktionen

- **Automatische Erkennung:** Findet Batteriesensoren anhand ihrer Zuordnung zu einem Home-Assistant-Bereich.
- **Batteriewarnungen:** Erkennt Geräte, deren Batteriestand unter einen konfigurierbaren Grenzwert fällt.
- **Kritische Batterien:** Erkennt besonders niedrige Batteriestände anhand eines eigenen Grenzwertes.
- **Offline-Erkennung:** Erkennt nicht erreichbare Batteriesensoren und vollständig offline befindliche Geräte.
- **Flexible Konfiguration:** Bereich, Anzeigename und Grenzwerte lassen sich individuell einstellen.
- **Optionale Überwachung:** Die Offline-Erkennung kann bei Bedarf deaktiviert werden.

## Konfiguration

Bei der Einrichtung werden folgende Einstellungen vorgenommen:

- Überwachter Home-Assistant-Bereich
- Individueller Name
- Batterieschwelle für Warnungen (Standard: 25 %)
- Kritische Batterieschwelle (Standard: 10 %)
- Aktivierung der Offline-Überwachung

Die erkannten Geräte werden automatisch anhand ihrer Bereichszuordnung berücksichtigt.

## Entwicklungsstand

AreaGuard befindet sich aktuell in aktiver Entwicklung.

Bereits umgesetzt:

- Einrichtung über den Home-Assistant-Konfigurationsdialog
- Automatische Erkennung von Batteriesensoren
- Bereichsbezogene Überwachung
- Konfigurierbare Batterieschwellen
- Getrennte Erfassung von Warnungen und kritischen Batterien
- Erkennung nicht erreichbarer Batteriesensoren und Geräte
- Automatische Aktualisierung bei Zustands- und Bereichsänderungen
- Optionsdialog zur nachträglichen Anpassung der Einstellungen

## Installation

Eine reguläre Installation und Veröffentlichung über HACS ist derzeit noch nicht verfügbar.

Während der Entwicklung kann AreaGuard manuell als Custom Integration installiert werden.

## Geplante Weiterentwicklung

AreaGuard wird schrittweise weiterentwickelt. Weitere Funktionen und Verbesserungen sind geplant.