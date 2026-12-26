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
- **Benachrichtigungseinstellungen:** Benachrichtigungen lassen sich für jede AreaGuard-Instanz individuell konfigurieren.
- **Individuelle Empfänger:** Auswahl eines vorhandenen Home-Assistant-Benachrichtigungsdienstes.
- **Benachrichtigungskategorien:** Warnungen, kritische Batteriestände, Offline-Meldungen und Wiederherstellungsmeldungen können separat aktiviert oder deaktiviert werden.
- **Testbenachrichtigung:** Eine Testnachricht kann über die Einstellungen ausgelöst werden.

## Konfiguration

Bei der Einrichtung werden folgende Einstellungen vorgenommen:

- Überwachter Home-Assistant-Bereich
- Individueller Name
- Batterieschwelle für Warnungen (Standard: 25 %)
- Kritische Batterieschwelle (Standard: 10 %)
- Aktivierung der Offline-Überwachung

Die erkannten Geräte werden automatisch anhand ihrer Bereichszuordnung berücksichtigt.

### Benachrichtigungen

Die Benachrichtigungen können nach der Einrichtung über die AreaGuard-Optionen konfiguriert werden.

Dabei stehen folgende Möglichkeiten zur Verfügung:

- Benachrichtigungen insgesamt aktivieren oder deaktivieren
- Empfänger über vorhandene Home-Assistant-Benachrichtigungsdienste auswählen
- Batteriewarnungen einzeln aktivieren oder deaktivieren
- Kritische Batteriewarnungen einzeln aktivieren oder deaktivieren
- Offline-Meldungen einzeln aktivieren oder deaktivieren
- Wiederherstellungsmeldungen einzeln aktivieren oder deaktivieren
- Testbenachrichtigung versenden

Die Einstellungen gelten jeweils für die betreffende AreaGuard-Instanz.

## Entwicklungsstand

AreaGuard befindet sich aktuell in aktiver Entwicklung.

Bereits umgesetzt:

- Einrichtung über den Home-Assistant-Konfigurationsdialog
- Automatische Erkennung von Batteriesensoren
- Bereichsbezogene Überwachung
- Konfigurierbare Batterieschwellen
- Getrennte Erfassung von Warnungen und kritischen
