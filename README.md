# Jebao für Home Assistant (inoffiziell)

Zeigt Jebao-Pumpen mit WLAN-Modul (Jebao-Aqua-App, GizWits-Plattform) in Home Assistant an. Nur lesend, lokal im Heimnetz, ohne Cloud. Inoffiziell und nicht mit Jebao verbunden.

**Status: 0.1.0, experimentell.** Getestet ist das Protokoll mit einer Jebao MDP-5000. Ob andere Modelle (Wavemaker, Doser) dasselbe Format liefern, ist offen.

| Wert | Quelle |
|---|---|
| Leistung in % | sicher (in der App geändert und im Paket wiedergefunden) |
| Läuft, Futtermodus | aus je einem Versuch abgeleitet |

Steuern ist bewusst nicht eingebaut. Die Jebao-Aqua-App funktioniert parallel weiter.

## Installation (HACS / Marketplace)
1. Einstellungen → Marketplace (bzw. HACS) → Menü → **Benutzerdefiniertes Repository / Add from link**.
2. `https://github.com/SaltCircuitLab/saltcircuit-ha-jebao`, Typ **Integration**.
3. Herunterladen, Home Assistant neu starten.
4. Einstellungen → Geräte & Dienste → **Integration hinzufügen** → *Jebao (inoffiziell)*. Home Assistant durchsucht das Heimnetz, gefundene Pumpen werden mit ihrer MAC-Adresse angezeigt.

## Technik
Ablauf und gemessene Pakete stehen in [docs/protokoll.md](docs/protokoll.md). Die Tests laufen ohne Home Assistant: `python3 -m unittest discover -s tests`.

Der Ablauf (Login, Statusabfrage) folgt dem Reverse-Engineering von [tancou/jebao-dosing-pump-md-4.4](https://github.com/tancou/jebao-dosing-pump-md-4.4) und [Apollon77/node-ph803w](https://github.com/Apollon77/node-ph803w). Der Code hier ist eigenständig geschrieben.

## Lizenz
MIT
