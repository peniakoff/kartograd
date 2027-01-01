import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from kartograd.config import ROOT

SHELL = shutil.which("pwsh") or shutil.which("powershell")
SCRIPT = "$GRIDSIZE 32\r\n$WORLDPOSITION 0.0 -60.0 0.0\r\n$HEIGHTSCALE 1000.0\r\n$SUNHEIGHTOVERRIDE 1\r\n"


@unittest.skipUnless(SHELL, "PowerShell is not installed")
class InstallTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.game, self.package = root / "the game", root / "package"
        self.maps = self.game / "media_soviet" / "save_terraineditor"
        template = self.game / "media_soviet" / "terrainblank"
        template.mkdir(parents=True)
        (template / "script.ini").write_bytes(SCRIPT.encode())
        (template / "headerE.bin").write_bytes(b"\x01" * 200)
        (template / "heightmap.dds").write_bytes(b"empty")
        (self.package / "files").mkdir(parents=True)
        (self.package / "files" / "heightmap.dds").write_bytes(b"mountains")
        shutil.copy(ROOT / "tools" / "install.ps1", self.package)
        settings = {"title": "Test", "worldY": "-12.0", "heightScale": "500.0", "gps": "16 50", "border": ["1 2 3 0", "4 5 6 1"]}
        (self.package / "map.json").write_text(json.dumps(settings))

    def install(self):
        command = [SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", self.package / "install.ps1", "-GamePath", self.game]
        return subprocess.run([str(part) for part in command], capture_output=True, text=True)

    def test_installs_next_to_other_maps_and_never_overwrites(self):
        (self.maps / "1001 - Mine").mkdir(parents=True)
        first = self.install()
        self.assertEqual(first.returncode, 0, first.stderr)
        target = self.maps / "1002 - Test"
        self.assertEqual((target / "heightmap.dds").read_bytes(), b"mountains")
        header = (target / "headerE.bin").read_bytes()
        self.assertEqual(header[:4] + header[54:], b"\x01" * 150)
        self.assertEqual(header[4:54].decode("utf-16le").rstrip("\0"), "Test")
        self.assertEqual(
            (target / "script.ini").read_bytes().decode(),
            "$GRIDSIZE 32\r\n$WORLDPOSITION 0.000000 -12.0 0.000000\r\n\r\n$GPS 16 50\r\n$HEIGHTSCALE 500.0\r\n"
            "$BORDER_POLYGON 2\r\n1 2 3 0\r\n4 5 6 1\r\n\r\n$SUNHEIGHTOVERRIDE 1\r\n",
        )
        self.assertNotEqual(self.install().returncode, 0)
        self.assertEqual(sorted(path.name for path in self.maps.iterdir()), ["1001 - Mine", "1002 - Test"])

    def test_keeps_the_header_of_a_map_finished_in_the_editor(self):
        (self.package / "files" / "headerE.bin").write_bytes(b"\x02" * 300)
        self.assertEqual(self.install().returncode, 0)
        header = (self.maps / "1001 - Test" / "headerE.bin").read_bytes()
        self.assertEqual(header[:4] + header[54:], b"\x02" * 250)
        self.assertEqual(header[4:54].decode("utf-16le").rstrip("\0"), "Test")

    def test_refuses_an_unknown_template(self):
        (self.game / "media_soviet" / "terrainblank" / "script.ini").write_text("$GRIDSIZE 32\n")
        self.assertNotEqual(self.install().returncode, 0)
        self.assertEqual(list(self.maps.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
