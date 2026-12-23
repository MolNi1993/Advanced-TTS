"""Fernzugriff: gekoppelte Geräte (Android-App) steuern die Warteschlange über das Netzwerk.

* ``netinfo``  – eigene Adressen (Heimnetz, Tailscale) und Einordnung von Gegenstellen
* ``certs``    – selbst erzeugtes TLS-Zertifikat; die App prüft dessen Fingerabdruck (aus dem QR-Code)
* ``store``    – gekoppelte Geräte (gespeichert wird nur der Hash des Zugangsschlüssels)
* ``inbox``    – Eingangsordner für gesendete Dateien
* ``server``   – HTTPS-Server (nur Standardbibliothek), läuft in eigenen Threads
* ``bridge``   – Verbindung zur Oberfläche: Zustand abbilden, Befehle im GUI-Thread ausführen
* ``osconf``   – Firewall-Regel, Autostart, Wachhalten: ``winconf`` (Windows) oder ``linuxconf`` (Linux)

Der Server ist standardmäßig ausgeschaltet. Schnittstelle: docs/FERNZUGRIFF.md
"""

API_VERSION = 1
PROTOCOL = "advtts"  # Kennung in GET /hello, unabhängig vom Namen der Ausgabe
DEFAULT_PORT = 47815
