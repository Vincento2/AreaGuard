# AreaGuard

**Eine Home-Assistant-Integration zur Überwachung von Batterien und Geräten nach Bereichen.**

AreaGuard hilft dabei, den Überblick über den Zustand von Geräten in Home Assistant zu behalten. Statt einzelne Batteriesensoren manuell kontrollieren zu müssen, fasst AreaGuard relevante Informationen für einen ausgewählten Bereich zusammen.

## Funktionen

- **Automatische Erkennung:** Findet Batteriesensoren anhand ihrer Zuordnung zu einem Home-Assistant-Bereich.
- **Batteriewarnungen:** Erkennt Geräte, deren Batteriestand den konfigurierbaren Warnwert erreicht oder unterschreitet.
- **Kritische Batterien:** Erkennt besonders niedrige Batteriestände anhand eines eigenen Grenzwertes.
- **Benachrichtigungen:** Verschickt automatisch Benachrichtigungen bei neuen normalen und kritischen Batteriewarnungen.
- **Doppelte Nachrichten vermeiden:** Benachrichtigungen werden nur bei einem Statuswechsel versendet.
- **Statusspeicherung:** Bereits aktive Warnungen bleiben auch nach einem Home-Assistant-Neustart erhalten, ohne erneut eine Nachricht auszulösen.
- **Testbenachrichtigung:** Ermöglicht das Überprüfen des ausgewählten Benachrichtigungsdienstes.
- **Offline-Erkennung:** Erkennt nicht erreichbare Batteriesensoren und vollständig offline befindliche Geräte.
- **Flexible Konfiguration:** Bereich, Anzeigename und Grenzwerte lassen sich individuell einstellen.
- **Optionale Überwachung:** Die Offline-Erkennung kann bei Bedarf deaktiviert werden.
- **Compact Card:** Kompakte Übersicht der Batterieüberwachung direkt im Home-Assistant-Dashboard.
- **Automatische Bereichsauswahl:** Auswahl einer vorhandenen AreaGuard-Instanz beim Erstellen der Karte.
- **Automatische Sensorerkennung:** Ordnet die benötigten Sensoren anhand ihrer Metadaten automatisch zu.
- **Automatische Card-Registrierung:** Die Compact Card wird direkt von der Integration bereitgestellt und im Home-Assistant-Frontend registriert. Eine manuelle Ressourcenregistrierung ist nicht erforderlich.

## Konfiguration

Bei der Einrichtung werden folgende Einstellungen vorgenommen:

- Überwachter Home-Assistant-Bereich
- Individueller Name
- Batterieschwelle für Warnungen (Standard: 25 %)
- Kritische Batterieschwelle (Standard: 10 %)
- Aktivierung der Offline-Überwachung

Die Benachrichtigungen können anschließend separat für jede AreaGuard-Instanz konfiguriert werden:

- Aktivierung der Benachrichtigungen
- Auswahl des Benachrichtigungsdienstes
- Aktivierung normaler Batteriewarnungen
- Aktivierung kritischer Batteriewarnungen
- Testbenachrichtigung

## Benachrichtigungslogik

AreaGuard unterscheidet zwischen drei Batteriezuständen:

- **Normal:** Batteriestand liegt über dem Warnwert.
- **Warnung:** Batteriestand liegt zwischen Warnwert und kritischem Grenzwert, einschließlich des Warnwertes.
- **Kritisch:** Batteriestand erreicht oder unterschreitet den kritischen Grenzwert.

Bei den Standardwerten von 25 % und 10 % gilt:

- Über 25 %: Normal
- Über 10 % bis einschließlich 25 %: Warnung
- 10 % und darunter: Kritisch

Eine Benachrichtigung wird nur ausgelöst, wenn ein Gerät einen neuen Warnstatus erreicht. Weitere Änderungen innerhalb desselben Status erzeugen keine zusätzlichen Nachrichten.

Nach einer Erholung des Batteriestandes wird der Status zurückgesetzt. Bei einem erneuten Absinken kann wieder eine Benachrichtigung ausgelöst werden.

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
- Bereichsbezogene Benachrichtigungseinstellungen
- Automatische normale und kritische Batteriebenachrichtigungen
- Vermeidung doppelter Benachrichtigungen
- Speicherung aktiver Warnstatus über Neustarts hinweg
- Testfunktion für Benachrichtigungsdienste
- Erste Version der AreaGuard Compact Card
- Automatische Bereichs- und Sensorerkennung für die Compact Card
- Automatische Bereitstellung und Registrierung der Compact Card
- Behebung einer veralteten Geräte-Registry-Abfrage zur Verbesserung der zukünftigen Home-Assistant-Kompatibilität

## Installation

Eine reguläre Installation und Veröffentlichung über HACS ist derzeit noch nicht verfügbar.

Während der Entwicklung kann AreaGuard manuell als Custom Integration installiert werden.

Die Compact Card wird dabei automatisch durch die Integration bereitgestellt. Eine separate Installation der JavaScript-Datei oder manuelle Registrierung als Dashboard-Ressource ist nicht notwendig.

## Geplante Weiterentwicklung

AreaGuard wird schrittweise weiterentwickelt. Weitere Funktionen und Verbesserungen sind geplant.