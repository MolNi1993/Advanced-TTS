# Remote access (since version 3)

**English** · [Deutsch](FERNZUGRIFF.md)

The Android app [Advanced TTS Remote](https://github.com/MolNi1993/Advanced-TTS-Remote) controls Advanced TTS over the
network: send files and text, start, pause and cancel the conversion, choose voice and speed, listen to finished MP3
files and download them. Remote access is **turned off by default** (*Tools → Remote access (Android)*).

## Two routes

| Route | When | Requirement |
|---|---|---|
| Wi-Fi / home network | phone and PC in the same network | none |
| Tailscale | on the go, without port forwarding in the router | Tailscale on PC and phone, same account |

Each route can be turned off on its own. The app checks all known addresses at the same time, prefers the home network
and switches by itself when the network changes. Requests from the internet (public sender addresses) are dropped
before a connection is established.

Another VPN on the PC (NordVPN, for example) can block both routes. Allow access to the local network in that VPN
("Stay invisible on LAN" off) and exclude Tailscale from it (split tunneling). Android allows only one active VPN at a
time.

## Security

* **Pairing:** the QR code contains addresses, port, certificate fingerprint and a one-time code (128 bits, 5 minutes,
  one pairing). After 10 wrong codes pairing is closed.
* **Encryption:** TLS 1.2/1.3 with a certificate generated on the PC (`remote/cert.pem`). The app accepts only the
  certificate whose fingerprint was in the QR code.
* **Access key:** 256 bits per device; the PC stores only its SHA-256 hash (`remote/devices.json`). Removed devices are
  locked out at once. After 30 invalid keys within 5 minutes an address is throttled.
* **Files:** files sent from the phone go to a separate inbox folder and are deleted as soon as the entry is removed
  from the list, at the latest when the program starts again. Only MP3 files from the queue and the output folder can
  be fetched, addressed by keys instead of paths.
* **Log:** requests, file names and keys do not appear in the debug log.
* **Firewall:** *Allow through Windows Firewall* creates a rule for this program only, limited to the local subnet and
  `100.64.0.0/10` (Tailscale). On Linux, *Allow through Firewall* opens the port in `ufw` or `firewalld`, limited to
  private networks and Tailscale (see [`LINUX.md`](LINUX.md#remote-access-and-firewall)).

## Structure

```
Android app ──HTTPS──► remote/server.py ──Hub──► remote/bridge.py ──signal──► GUI thread (queue, settings)
```

The server uses only the Python standard library, runs in its own threads and does not know the user interface.
`bridge.py` captures the state every 0.4 s and runs commands in the GUI thread. Actions started from the phone never
open a question on the PC; the app gets an error code instead. Anything that arrives with "convert immediately" during
a running conversion starts automatically afterwards.

## Interface (version 1)

Base: `https://<address>:47815/api/v1`, JSON, `Authorization: Bearer <access key>`.

| Call | Purpose |
|---|---|
| `GET /hello` | detection (no key): `app` (`advtts`), `api`, `server_id` |
| `POST /pair` | `{code, device}` → `{token}` (no key) |
| `POST /unpair` | remove the pairing |
| `GET /state?since=<rev>&wait=<s>` | state; waits up to 25 s for a change |
| `POST /upload?name=&start=0/1&id=` | file as raw data; the same `id` is queued only once |
| `POST /text` | `{name, text, start, upload_id}` |
| `POST /action/<name>` | `start`, `restart_all`, `pause`, `resume`, `cancel_current`, `cancel_all`, `clear_finished` |
| `POST /items/<id>/remove`, `/retry` | remove an entry, convert it again |
| `POST /settings` | `language`, `engine`, `voices` (`{"hi": "<voice id>", …}`; `voice_de` and `voice_en` still work), `speed`, `bitrate`, `split_mode`, `split_minutes`, `on_existing` |
| `GET /library` | MP3 files in the output folder (newest 300) |
| `GET /files/<key>` | MP3, with `Range` |

Errors: HTTP status and `{"error": "<code>"}`, for example `not_paired`, `route_disabled`, `not_ready`, `busy`, `empty`,
`all_done`, `item_active`, `unsupported_type`, `too_large`, `disk_full`, `app_busy`.

## Tests

* `python tests/remote_test.py` – server from the outside, with the real main window and a speech dummy
* `python tests/remote_demo.py <folder>` – counterpart for the tests of the Android app
