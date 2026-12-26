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
        self.assertEqual(manifest["requirements"], ["androidtvremote2==0.3.3"])
        self.assertEqual(manifest["version"], "1.0.0")

    def test_required_files(self) -> None:
        required = {
            "__init__.py",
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

if __name__ == "__main__":
    unittest.main()
