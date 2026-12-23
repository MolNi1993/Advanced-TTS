# Advanced TTS unter Linux

[English](LINUX.md) · **Deutsch**

Die Linux-Version entsteht aus demselben Quellcode wie die Windows-Version und hat dieselben Funktionen, Stimmen und Modelle. Hier
steht, was unter Linux anders ist.

## Voraussetzungen

| | |
|---|---|
| System | 64 bit (x86-64) mit glibc ab 2.28 und grafischem Desktop (X11 oder Wayland) |
| Grafikkarte | empfohlen: NVIDIA mit mindestens 8 GB VRAM und dem proprietären Treiber ab 570 (ab 560 mit CUDA 12.6). AMD- und Intel-Karten werden nicht genutzt; die App rechnet dann auf der CPU |
| Speicher | 16 GB RAM, rund 15–20 GB freier Speicherplatz für Laufzeit und alle Modelle |

Den Treiber prüft `nvidia-smi`. Der freie Treiber *nouveau* unterstützt kein CUDA.

## Installation

**AppImage**

```bash
chmod +x Advanced-TTS-v4.0.0-linux-x86_64.AppImage
./Advanced-TTS-v4.0.0-linux-x86_64.AppImage
```

Meldet der Start fehlendes FUSE, das Paket `fuse3` installieren oder die Datei mit `--appimage-extract-and-run` starten.
Programme wie *Gear Lever* oder *AppImageLauncher* tragen das AppImage ins Anwendungsmenü ein.

**Debian, Ubuntu, Linux Mint**

```bash
sudo apt install ./Advanced-TTS-v4.0.0-linux-amd64.deb
```

Das Programm liegt danach unter `/opt/advanced-tts`; gestartet wird es über das Menü oder mit `advanced-tts`.

Prüfsummen: `sha256sum -c SHA256SUMS.txt`

Beim ersten Start öffnet sich die Modellverwaltung. „Empfohlene Komponenten installieren“ lädt die TTS-Laufzeit und die Modelle
herunter. Die Laufzeit bringt ihr eigenes Python mit; am System wird nichts installiert.

## Wo die Daten liegen

Alles liegt in `~/.local/share/advanced-tts` (bzw. `$XDG_DATA_HOME/advanced-tts`):

| Ordner oder Datei | Inhalt |
|---|---|
| `models` | Sprachmodelle |
| `runtime` | TTS-Laufzeit (Python 3.12, PyTorch) |
| `voices` | eigene Stimmen |
| `tools` | LibreOffice, falls die App es eingerichtet hat |
| `logs` | Debug-Protokolle; Benutzerordner, Benutzer- und Rechnername sind durch `$HOME`, `$USER` und `$HOSTNAME` ersetzt |
| `remote` | Fernzugriff: Zertifikat, gekoppelte Geräte, Eingangsordner |
| `settings.json`, `pronunciation.json` | Einstellungen und Aussprachewörterbuch |

Fertige MP3-Dateien landen im Ordner „Advanced TTS“ im Dokumente-Ordner, sofern kein anderer gewählt ist. Ein eingeschalteter
Autostart ist die Datei `~/.config/autostart/advanced-tts.desktop`.

## Desktop

- **Infobereich:** KDE Plasma, Xfce, Cinnamon, MATE und Ubuntu zeigen das Symbol sofort. Reines GNOME (Fedora, Debian) braucht die
  Erweiterung *AppIndicator and KStatusNotifierItem Support*. Ohne Infobereich behält die App ihr Fenster; Benachrichtigungen kommen trotzdem.
- **Dateidialoge** stellt der Desktop (XDG Desktop Portal). Fehlt das Portal, nimmt die App eigene Dialoge.
- **Schriften:** Erscheinen chinesische, indische oder arabische Zeichen als Kästchen, die Noto-Schriften installieren:
  `sudo apt install fonts-noto-core fonts-noto-cjk` (Fedora: `google-noto-sans-*-fonts`, Arch: `noto-fonts noto-fonts-cjk`).
- **Hörproben** spielt `pw-play`, `paplay`, `aplay`, `ffplay` oder `mpv` ab, je nachdem, was installiert ist.

## `.doc`-Dateien

Ein installiertes LibreOffice wird automatisch gefunden, auch als Flatpak. Die Snap-Fassung darf den Arbeitsordner der App nicht
lesen und wird übergangen. Gibt es keines, lädt *Extras → Modellverwaltung → Zusatzkomponenten* das offizielle LibreOffice
und entpackt es in den Datenordner, ohne Administratorrechte und auf jeder Distribution.

## Fernzugriff und Firewall

Der [Fernzugriff](FERNZUGRIFF.md) funktioniert wie unter Windows. Ist `ufw` oder `firewalld` aktiv, öffnet *Firewall freigeben* im
Dialog den Port 47815 für private Netze und Tailscale; das System fragt nach dem Administratorkennwort. Dasselbe von Hand mit `ufw`:

```bash
for net in 192.168.0.0/16 10.0.0.0/8 172.16.0.0/12 100.64.0.0/10; do
  sudo ufw allow proto tcp from $net to any port 47815 comment 'Advanced TTS Remote'
done
```

„Energiesparmodus verhindern“ nutzt `systemd-inhibit`.

## Entfernen

```bash
sudo apt remove advanced-tts            # .deb; beim AppImage einfach die Datei löschen
rm -r ~/.local/share/advanced-tts       # Modelle, Laufzeit, Einstellungen und eigene Stimmen
```

## Fehlerhilfe

| Problem | Lösung |
|---|---|
| Es steht „CPU“ da, obwohl eine NVIDIA-Karte eingebaut ist | `nvidia-smi` muss funktionieren; danach in der Modellverwaltung die Laufzeit neu installieren |
| TTS-Prozess startet nicht | `advanced-tts --selftest-worker` ausführen, das Ergebnis steht im Debug-Protokoll |
| Programm startet nicht | im Terminal starten und die Meldung lesen; unter Wayland `QT_QPA_PLATFORM=xcb advanced-tts` versuchen |
| „Nicht genug Grafikspeicher“ | andere GPU-Programme schließen, Einstellungen → GPU & Technik → Stapelgröße verringern |

## Aus dem Quellcode bauen

Direkt starten (Python 3.12, [uv](https://docs.astral.sh/uv/)):

```bash
uv venv build_env --python 3.12
uv pip install --python build_env/bin/python --python-platform x86_64-manylinux_2_28 \
  --overrides packaging/linux/overrides.txt -r packaging/linux/requirements-build.txt
build_env/bin/python src/main.py
```

FFmpeg, Tesseract und uv kommen dann aus dem System.

Pakete bauen:

```bash
# Hilfsprogramme aus den Quellen (FFmpeg, Tesseract, sdocx-cli, OpenCV) und Downloads mit Prüfsumme (uv, X11-Bibliotheken, AppImage-Laufzeit)
packaging/linux/prepare_tools.sh ../toolcache
# schlankes OpenCV ohne Video-Codecs statt des fertigen Pakets (je Datei 30 MB weniger)
uv pip install --python build_env/bin/python --no-deps ../toolcache/wheels/opencv_python_headless-*.whl
# Übersetzungsprüfung, PyInstaller, AppImage und .deb
packaging/linux/build_release.sh build_env ../toolcache ../release
```

Die Pakete laufen auf Systemen, deren glibc mindestens so neu ist wie die des verwendeten Compilers. Die veröffentlichten sind mit den
Compilern von conda-forge für glibc 2.28 gebaut:

```bash
micromamba create -n build -c conda-forge sysroot_linux-64=2.28 gcc_linux-64=14 gxx_linux-64=14 cmake make nasm pkg-config rust patchelf squashfs-tools
export CC=x86_64-conda-linux-gnu-gcc CXX=x86_64-conda-linux-gnu-g++ STRIP=x86_64-conda-linux-gnu-strip
export AR=x86_64-conda-linux-gnu-gcc-ar NM=x86_64-conda-linux-gnu-nm RANLIB=x86_64-conda-linux-gnu-gcc-ranlib
```

Tests: `python tests/linux_test.py` (Linux-Teile), `python tests/remote_exe_test.py <AppImage> <Datenordner> <Arbeitsordner>`
(fertiges Programm mit echter Sprachausgabe).
