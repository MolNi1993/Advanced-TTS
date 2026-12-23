# Fernzugriff (seit Version 3)

[English](REMOTE-ACCESS.md) · **Deutsch**

Die Android-App „[Advanced TTS Remote](https://github.com/MolNi1993/Advanced-TTS-Remote)“ steuert Advanced TTS über das Netzwerk: Dateien und Texte senden, Umwandlung
starten, pausieren und abbrechen, Stimme und Tempo wählen, fertige MP3-Dateien anhören und herunterladen.
Der Fernzugriff ist **standardmäßig ausgeschaltet** (*Extras → Fernzugriff (Android)*).

## Zwei Wege

| Weg | Wann | Voraussetzung |
|---|---|---|
| WLAN/Heimnetz | Handy und PC im selben Netz | keine |
| Tailscale | unterwegs, ohne Portfreigabe im Router | Tailscale auf PC und Handy, gleiches Konto |

Beide Wege lassen sich einzeln abschalten. Die App prüft alle bekannten Adressen gleichzeitig, bevorzugt das
Heimnetz und wechselt bei Netzänderungen selbst. Anfragen aus dem Internet (öffentliche Absenderadressen)
trennt der Server vor dem Verbindungsaufbau.

Läuft auf dem PC ein weiteres VPN (z. B. NordVPN), kann es beide Wege blockieren. Abhilfe: Zugriff auf das
lokale Netz erlauben („Auf LAN unsichtbar bleiben“ ausschalten) und Tailscale vom VPN ausnehmen (Split Tunneling).
Android erlaubt nur ein aktives VPN gleichzeitig.

## Sicherheit

* **Kopplung:** Der QR-Code enthält Adressen, Port, Fingerabdruck des Zertifikats und einen Einmalcode
  (128 Bit, 5 Minuten, eine Kopplung). Nach 10 falschen Codes wird die Kopplung geschlossen.
* **Verschlüsselung:** TLS 1.2/1.3 mit selbst erzeugtem Zertifikat (`remote/cert.pem`). Die App akzeptiert
  ausschließlich das Zertifikat mit dem Fingerabdruck aus dem QR-Code.
* **Zugangsschlüssel:** je Gerät 256 Bit; auf dem PC liegt nur der SHA-256-Hash (`remote/devices.json`).
  Entfernte Geräte sind sofort gesperrt. Nach 30 ungültigen Schlüsseln in 5 Minuten wird die Adresse gebremst.
* **Dateien:** Gesendete Dateien landen in einem eigenen Eingangsordner und werden gelöscht, sobald der Eintrag
  aus der Liste entfernt wird, spätestens beim nächsten Programmstart. Abrufbar sind nur MP3-Dateien aus der
  Warteschlange und dem Ausgabeordner, angesprochen über Schlüssel statt über Pfade.
* **Protokoll:** Zugriffe, Dateinamen und Schlüssel stehen nicht im Debug-Protokoll.
* **Firewall:** *Windows-Firewall freigeben* legt eine Regel nur für dieses Programm an, beschränkt auf das eigene
  Subnetz und `100.64.0.0/10` (Tailscale). Unter Linux öffnet *Firewall freigeben* den Port in `ufw` oder `firewalld`,
  beschränkt auf private Netze und Tailscale (siehe [`LINUX.de.md`](LINUX.de.md#fernzugriff-und-firewall)).

## Aufbau

```
Android-App ──HTTPS──► remote/server.py ──Hub──► remote/bridge.py ──Signal──► GUI-Thread (Warteschlange, Einstellungen)
```

Der Server (nur Python-Standardbibliothek) läuft in eigenen Threads und kennt die Oberfläche nicht. `bridge.py`
bildet alle 0,4 s den Zustand ab und führt Befehle im GUI-Thread aus. Vom Handy gestartete Aktionen öffnen am PC
keine Rückfragen, sondern liefern einen Fehlercode an die App. Neues, das während einer Umwandlung mit „Sofort
umwandeln“ eintrifft, startet automatisch danach.

## Schnittstelle (Version 1)

Basis: `https://<adresse>:47815/api/v1`, JSON, `Authorization: Bearer <Zugangsschlüssel>`.

| Aufruf | Zweck |
|---|---|
| `GET /hello` | Erkennung (ohne Schlüssel): `app` (`advtts`), `api`, `server_id` |
| `POST /pair` | `{code, device}` → `{token}` (ohne Schlüssel) |
| `POST /unpair` | Kopplung aufheben |
| `GET /state?since=<rev>&wait=<s>` | Zustand; wartet bis zu 25 s auf eine Änderung |
| `POST /upload?name=&start=0/1&id=` | Datei als Rohdaten; gleiche `id` wird nur einmal eingereiht |
| `POST /text` | `{name, text, start, upload_id}` |
| `POST /action/<name>` | `start`, `restart_all`, `pause`, `resume`, `cancel_current`, `cancel_all`, `clear_finished` |
| `POST /items/<id>/remove`, `/retry` | Eintrag entfernen, erneut umwandeln |
| `POST /settings` | `language`, `engine`, `voices` (`{"hi": "<Stimmen-ID>", …}`; `voice_de` und `voice_en` gehen weiterhin), `speed`, `bitrate`, `split_mode`, `split_minutes`, `on_existing` |
| `GET /library` | MP3-Dateien im Ausgabeordner (neueste 300) |
| `GET /files/<schlüssel>` | MP3, mit `Range` |

Fehler: HTTP-Status und `{"error": "<code>"}`, z. B. `not_paired`, `route_disabled`, `not_ready`, `busy`, `empty`,
`all_done`, `item_active`, `unsupported_type`, `too_large`, `disk_full`, `app_busy`.

## Tests

* `python tests/remote_test.py` – Server von außen, mit echtem Hauptfenster und Sprach-Attrappe
* `python tests/remote_demo.py <ordner>` – Gegenstelle für die Tests der Android-App
