from __future__ import annotations

import json
from pathlib import Path
import unittest

ROOT = Path(__file__).parents[1]
INTEGRATION = ROOT / "custom_components" / "xiaomi_tv_a2_local"

class RepositoryTests(unittest.TestCase):
    def test_manifest(self) -> None:
        manifest = json.loads((INTEGRATION / "manifest.json").read_text())
        self.assertEqual(manifest["domain"], "xiaomi_tv_a2_local")
        self.assertEqual(manifest["requirements"], ["androidtvremote2>=0.3.3", "cryptography>=42.0"])
        self.assertEqual(manifest["version"], "1.0.6")

    def test_required_files(self) -> None:
        required = {
            "__init__.py",
            "certificate.py",
            "api.py",
            "button.py",
            "config_flow.py",
            "const.py",
            "diagnostics.py",
            "icons.json",
            "manifest.json",
            "media_player.py",
            "remote.py",
            "sensor.py",
            "services.py",
            "services.yaml",
            "strings.json",
            "translations/en.json",
        }
        paths = {
            str(path.relative_to(INTEGRATION))
            for path in INTEGRATION.rglob("*")
            if path.is_file()
        }
        self.assertTrue(required.issubset(paths))

    def test_xiaomi_certificate_shape(self) -> None:
        from cryptography import x509
        from custom_components.xiaomi_tv_a2_local.certificate import (
            CERT_COMMON_NAME,
            generate_client_certificate,
        )
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            certfile = Path(tmp) / "client.pem"
            keyfile = Path(tmp) / "client.key"
            generate_client_certificate(certfile, keyfile)
            certificate = x509.load_pem_x509_certificate(certfile.read_bytes())

        common_names = certificate.subject.get_attributes_for_oid(
            x509.NameOID.COMMON_NAME
        )
        self.assertEqual(common_names[0].value, CERT_COMMON_NAME)
        with self.assertRaises(x509.ExtensionNotFound):
            certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName)
        with self.assertRaises(x509.ExtensionNotFound):
            certificate.extensions.get_extension_for_class(x509.BasicConstraints)


if __name__ == "__main__":
    unittest.main()
