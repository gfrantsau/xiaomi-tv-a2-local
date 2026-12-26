from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

CERT_COMMON_NAME = "Home Assistant - Xiaomi TV A2 Local"
CERT_VALIDITY_DAYS = 3650


def generate_client_certificate(certfile: Path, keyfile: Path, common_name: str = CERT_COMMON_NAME) -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    now = datetime.now(timezone.utc)
    subject = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, common_name)]
    )
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=CERT_VALIDITY_DAYS))
        .sign(key, hashes.SHA256())
    )

    certfile.parent.mkdir(parents=True, exist_ok=True)
    certfile.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    keyfile.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )


def is_xiaomi_certificate(certfile: Path, keyfile: Path, common_name: str = CERT_COMMON_NAME) -> bool:
    if not certfile.is_file() or not keyfile.is_file():
        return False

    try:
        certificate = x509.load_pem_x509_certificate(certfile.read_bytes())
        common_names = certificate.subject.get_attributes_for_oid(
            NameOID.COMMON_NAME
        )
        if len(common_names) != 1 or common_names[0].value != common_name:
            return False

        for extension_type in (
            x509.SubjectAlternativeName,
            x509.BasicConstraints,
        ):
            try:
                certificate.extensions.get_extension_for_class(extension_type)
            except x509.ExtensionNotFound:
                continue
            return False

        private_key = serialization.load_pem_private_key(
            keyfile.read_bytes(),
            password=None,
        )
        public_key = certificate.public_key()
        return public_key.public_numbers() == private_key.public_key().public_numbers()
    except Exception:
        return False
