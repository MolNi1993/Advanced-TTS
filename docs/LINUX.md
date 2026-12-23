# Advanced TTS on Linux

**English** · [Deutsch](LINUX.de.md)

The Linux version is built from the same source code as the Windows version and has the same functions, voices and models. This
page covers what is different on Linux.

## Requirements

| | |
|---|---|
| System | 64-bit (x86-64) with glibc 2.28 or newer and a graphical desktop (X11 or Wayland) |
| Graphics card | recommended: NVIDIA with at least 8 GB VRAM and the proprietary driver ≥ 570 (≥ 560 works with CUDA 12.6). AMD and Intel cards are not used; the app then computes on the CPU |
| Memory | 16 GB RAM, about 15–20 GB free disk space for the runtime and all models |

Check the driver with `nvidia-smi`. The open-source driver *nouveau* does not support CUDA.

## Installation

**AppImage**

```bash
chmod +x Advanced-TTS-v4.0.0-linux-x86_64.AppImage
./Advanced-TTS-v4.0.0-linux-x86_64.AppImage
```

If the message says that FUSE is missing, install the package `fuse3`, or start the file with `--appimage-extract-and-run`.
Programs such as *Gear Lever* or *AppImageLauncher* add the AppImage to the application menu.

**Debian, Ubuntu, Linux Mint**

```bash
sudo apt install ./Advanced-TTS-v4.0.0-linux-amd64.deb
```

The program is installed to `/opt/advanced-tts`; start it from the menu or with `advanced-tts`.

Checksums: `sha256sum -c SHA256SUMS.txt`

On first start the model manager opens. "Install Recommended Components" downloads the TTS runtime and the models. The runtime uses
its own Python; nothing is installed into the system.

## Where the data is

Everything is in `~/.local/share/advanced-tts` (or `$XDG_DATA_HOME/advanced-tts`):

| Folder or file | Content |
|---|---|
| `models` | speech models |
| `runtime` | TTS runtime (Python 3.12, PyTorch) |
| `voices` | your own voices |
| `tools` | LibreOffice, if the app has set it up |
| `logs` | debug logs; home folder, user name and computer name are replaced by `$HOME`, `$USER` and `$HOSTNAME` |
| `remote` | remote access: certificate, paired devices, inbox |
| `settings.json`, `pronunciation.json` | settings and pronunciation dictionary |

Finished MP3 files go to the folder "Advanced TTS" in your documents folder unless you choose another one. Autostart, if turned on,
is the file `~/.config/autostart/advanced-tts.desktop`.

## Desktop

- **Tray icon:** KDE Plasma, Xfce, Cinnamon, MATE and Ubuntu show it right away. Plain GNOME (Fedora, Debian) needs the
  extension *AppIndicator and KStatusNotifierItem Support*. Without a tray the app keeps its window; notifications still work.
- **File dialogs** come from the desktop (XDG Desktop Portal). If no portal is installed, the app uses its own dialogs.
- **Fonts:** for Chinese, Hindi, Bengali, Arabic and Urdu install the Noto fonts if characters are shown as boxes:
  `sudo apt install fonts-noto-core fonts-noto-cjk` (Fedora: `google-noto-sans-*-fonts`, Arch: `noto-fonts noto-fonts-cjk`).
- **Voice samples** are played with `pw-play`, `paplay`, `aplay`, `ffplay` or `mpv`, whichever is installed.

## `.doc` files

An installed LibreOffice is found automatically, also as a Flatpak. The Snap version cannot read the app's working folder and is
skipped. If there is none, *Tools → Model Manager → Additional Components* downloads the official LibreOffice and unpacks it
into the data folder, without admin rights and on every distribution.

## Remote access and firewall

[Remote access](REMOTE-ACCESS.md) works as on Windows. If `ufw` or `firewalld` is active, *Allow through Firewall* in the
dialog opens port 47815 for private networks and Tailscale; the system asks for the administrator password. The same by hand with `ufw`:

```bash
for net in 192.168.0.0/16 10.0.0.0/8 172.16.0.0/12 100.64.0.0/10; do
  sudo ufw allow proto tcp from $net to any port 47815 comment 'Advanced TTS Remote'
done
```

"Prevent sleep mode" uses `systemd-inhibit`.

## Removal

```bash
sudo apt remove advanced-tts            # .deb; for the AppImage just delete the file
rm -r ~/.local/share/advanced-tts       # models, runtime, settings and your own voices
```

## Troubleshooting

| Problem | Solution |
|---|---|
| "CPU" is shown although there is an NVIDIA card | `nvidia-smi` must work; then reinstall the runtime in the model manager |
| TTS process does not start | run `advanced-tts --selftest-worker`; the result is in the debug log |
| Program does not start | start it in a terminal and read the message; on Wayland try `QT_QPA_PLATFORM=xcb advanced-tts` |
| "Not enough graphics memory" | close other GPU programs, Settings → GPU & Advanced → reduce the batch size |

## Building from source

Running it directly (Python 3.12, [uv](https://docs.astral.sh/uv/)):

```bash
uv venv build_env --python 3.12
uv pip install --python build_env/bin/python --python-platform x86_64-manylinux_2_28 \
  --overrides packaging/linux/overrides.txt -r packaging/linux/requirements-build.txt
build_env/bin/python src/main.py
```

FFmpeg, Tesseract and uv are then taken from the system.

Building the packages:

```bash
# helper programs from source (FFmpeg, Tesseract, sdocx-cli, OpenCV) and downloads with checksums (uv, X11 libraries, AppImage runtime)
packaging/linux/prepare_tools.sh ../toolcache
# slim OpenCV without video codecs instead of the ready-made package (30 MB less per file)
uv pip install --python build_env/bin/python --no-deps ../toolcache/wheels/opencv_python_headless-*.whl
# translation check, PyInstaller, AppImage and .deb
packaging/linux/build_release.sh build_env ../toolcache ../release
```

The packages run on systems whose glibc is at least as new as that of the compiler used. The published ones were built with the
conda-forge compilers for glibc 2.28:

```bash
micromamba create -n build -c conda-forge sysroot_linux-64=2.28 gcc_linux-64=14 gxx_linux-64=14 cmake make nasm pkg-config rust patchelf squashfs-tools
export CC=x86_64-conda-linux-gnu-gcc CXX=x86_64-conda-linux-gnu-g++ STRIP=x86_64-conda-linux-gnu-strip
export AR=x86_64-conda-linux-gnu-gcc-ar NM=x86_64-conda-linux-gnu-nm RANLIB=x86_64-conda-linux-gnu-gcc-ranlib
```

Tests: `python tests/linux_test.py` (Linux parts), `python tests/remote_exe_test.py <AppImage> <data folder> <work folder>`
(finished program with real speech output).
