# Änderungen

## 0.1.1
- Salt-Circuit-Icon für die Integration (ab Home Assistant 2026.3 sichtbar in Geräte & Dienste und HACS).

## 0.1.0
- Erste Version, nur lesend, getestet nur mit einer Jebao MDP-5000.
- Suche im Heimnetz (offener Port 12416, Antwort auf die UDP-Suche), Zuordnung über die MAC-Adresse. Ändert sich die IP, wird die Pumpe automatisch neu gefunden.
- Entitäten: Läuft, Futtermodus (beide aus je einem Versuch abgeleitet) und Leistung in Prozent.
