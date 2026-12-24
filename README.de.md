# Soehnle Airfresh Clean Connect 500 für Home Assistant

Steuert den Luftreiniger Soehnle Airfresh Clean Connect 500 (AC500) lokal über
Bluetooth, ohne Cloud, App oder Konto.

> Inoffizielles Projekt ohne Verbindung zu Soehnle oder Leifheit. Nutzung auf eigene Gefahr.

## Funktionen

- **Ventilator** mit vier Stufen sowie Automatik und Nachtmodus
- **Schalter** für Betrieb, Automatik, Nachtmodus, UV-C und Signalton
- **Abschalttimer**: 2, 4 oder 8 Stunden
- **Sensoren**: PM2,5, Temperatur, Luftqualität, Filterstunden

Der Nachtmodus läuft immer auf der kleinsten Stufe.

## Voraussetzungen

- Home Assistant 2026.10 oder neuer
- Bluetooth-Adapter in Reichweite oder ein
  [ESPHome-Bluetooth-Proxy](https://esphome.io/components/bluetooth_proxy.html)
  mit `active: true`. Ein Verbindungsplatz ist dauerhaft belegt.
- Das Bluetooth-Symbol am Gerät leuchtet, und die Soehnle-App ist nicht verbunden.

Shelly-Geräte eignen sich nicht als Proxy, weil sie keine Verbindungen aufbauen können.

## Installation

1. HACS > Drei-Punkte-Menü > *Benutzerdefinierte Repositories*
2. `https://github.com/Gubelat/ha-soehnle-ac500` als *Integration* hinzufügen
3. Herunterladen und Home Assistant neu starten
4. *Einstellungen > Geräte & Dienste*: Der Luftreiniger wird dort gefunden

Ohne HACS: den Ordner `custom_components/soehnle_ac500` nach
`/config/custom_components/` kopieren und neu starten.

Koppeln war beim Testgerät nicht nötig. Werden Befehle nie bestätigt, in Home
Assistant *Koppeln* drücken und danach die Bluetooth-Taste am Gerät.

Getestet mit einem einzigen Gerät. Rückmeldungen sind willkommen.
