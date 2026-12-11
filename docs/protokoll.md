# Protokoll der Jebao-Pumpen (GizWits, lokal)

Gemessen an einer Jebao MDP-5000 am 2026-12-11. Referenz für den Ablauf: das Reverse-Engineering
von `tancou/jebao-dosing-pump-md-4.4` (Fork von `Apollon77/node-ph803w`). Die Datenpunkte
dieses Projekts gelten für einen pH-Controller, nicht für Jebao.

## Verbindung

- TCP-Port 12416 ist offen, 80, 443, 1883 und 8080 sind zu.
- Die Jebao-Aqua-App funktioniert gleichzeitig mit einer lokalen Verbindung.

## Paketaufbau

`00 00 00 03 | Länge (Varint) | 00 00 | Typ | Nutzdaten`

Die Länge zählt ab den beiden Nullbytes. Statuspakete sind 306 Byte lang (`b2 02`), also
zweistellig: ein Parser mit einem Längenbyte schneidet sie falsch ab.

## Ablauf (nur lesend)

1. `06` senden, Antwort `07` mit 10 Zeichen Passcode (`00 0a` + 10 Bytes)
2. Nutzdaten der Antwort mit Typ `08` zurücksenden, Antwort `09 00` = Login in Ordnung
3. `90 02` senden, danach kommen Statuspakete vom Typ `91`
4. Alle 4 Sekunden `15` senden, Antwort `16`

Zusätzlich kommt direkt nach dem Login ein Paket vom Typ `62` (Nutzdaten `00`), Bedeutung unbekannt.

## Statuspaket (Typ 91), Nutzdaten

| Byte | Bedeutung | Stand |
|---|---|---|
| 0 | `03` im ersten Paket, später `04` | unbekannt |
| 1 | Bit 0 = Pumpe läuft, Bit 2 = Futtermodus, Bit 4 immer gesetzt | aus je einem Versuch abgeleitet |
| 2 | Leistung in Prozent | sicher (70 -> 60 -> 70) |
| 3 bis 19 | `0a 64 00 14 1a` und `0c 0b 00 16 01 1c 00 00 00 00 01 64` | unbekannt |
| ab 20 | Füllbytes `ee`, letztes Byte `00` | ohne Daten |

Die Bytes 8 bis 13 änderten sich einmal von selbst (`07 15 00 14 04 29` zu `0c 0b 00 16 01 1c`).

## Suche per UDP (Port 12414)

Anfrage: `00 00 00 03 03 00 00 03`. Die Pumpe antwortet auf eine Anfrage direkt an ihre Adresse
(ob sie auch auf Broadcast antwortet, ist nicht geklärt; die Integration fragt daher jede Adresse
mit offenem Port 12416 einzeln an).

Antwort (Typ `04`), Felder mit zwei Byte Länge: Geräte-ID (22 Zeichen, steht in der App unter
„Geräteinformation“), MAC (6 Byte), Hardwarekennung (8 Zeichen), Produktschlüssel (32 Zeichen).
Danach Server (`euapi.gizwits.com:80`), Version des WLAN-Moduls (`4.1.4`) und `03030000` als Text.
Zugeordnet wird die Pumpe über die MAC.
