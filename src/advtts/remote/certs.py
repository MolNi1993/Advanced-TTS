"""Selbst signiertes TLS-Zertifikat für den Fernzugriff.

Die Android-App vertraut keiner Zertifizierungsstelle, sondern genau diesem Zertifikat: Der
SHA-256-Fingerabdruck steht im QR-Code und wird bei jeder Verbindung geprüft.
"""
from __future__ import annotations

import base64
import datetime
import hashlib
import logging
import os
from pathlib import Path

from .. import APP_SHORT

log = logging.getLogger(__name__)


def ensure_certificate(folder: Path) -> tuple[Path, Path, str]:
    """Liefert (Zertifikat, Schlüssel, Fingerabdruck). Erzeugt beides beim ersten Aufruf."""
    folder.mkdir(parents=True, exist_ok=True)
    cert_file, key_file = folder / "cert.pem", folder / "key.pem"
    if cert_file.exists() and key_file.exists():
        try:
            return cert_file, key_file, _fingerprint(cert_file)
        except Exception:  # noqa: BLE001
            log.warning("Zertifikat unlesbar – es wird ein neues erzeugt (Geräte müssen neu gekoppelt werden)")
    _create(cert_file, key_file)
    return cert_file, key_file, _fingerprint(cert_file)


def _fingerprint(cert_file: Path) -> str:
    from cryptography import x509
    from cryptography.hazmat.primitives.serialization import Encoding

    der = x509.load_pem_x509_certificate(cert_file.read_bytes()).public_bytes(Encoding.DER)
    return base64.urlsafe_b64encode(hashlib.sha256(der).digest()).decode().rstrip("=")


def _create(cert_file: Path, key_file: Path) -> None:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, APP_SHORT)])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=2))
        .not_valid_after(now + datetime.timedelta(days=365 * 20))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("advtts.local")]), critical=False)
        .sign(key, hashes.SHA256())
    )
    fd = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    log.info("Zertifikat für den Fernzugriff erzeugt")
