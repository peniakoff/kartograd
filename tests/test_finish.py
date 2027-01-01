import json
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from kartograd import finish

BUILDINGS = struct.pack("<II", 3, 0) + b"".join(
    name.ljust(64, b"\0") + struct.pack("<I", count) + bytes(70 * count)
    for name, count in ((b"zoll_air_west", 1), (b"zoll_sahy", 1), (b"zoll_siatre", 2))
) + bytes(4)


class FinishTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        media = Path(folder.name) / "media_soviet"
        self.package = Path(folder.name) / "package"
        self.saved = media / "save_terraineditor" / "1001 - Test"
        for path in (media / "terrainblank", self.saved, self.package / "files"):
            path.mkdir(parents=True)
        for name, blank, saved in (("headerE.bin", b"1", b"2"), ("material.mtl", b"game", b"game"), ("road.bin", b"", b"road"), ("buildings.bin", b"", BUILDINGS)):
            (media / "terrainblank" / name).write_bytes(blank)
            (self.saved / name).write_bytes(saved)
        (self.saved / "script.ini").write_bytes(b"$GPS 1 2\r\n$BORDER_POLYGON 2\r\n1 2 3 0\r\n4 5 6 1\r\n\r\n$END\r\n")
        (self.package / "files" / "old.bin").write_bytes(b"old")
        (self.package / "map.json").write_text(json.dumps({"title": "Test", "border": []}))

    def test_takes_changes_and_leaves_out_game_files(self):
        finish.run(SimpleNamespace(package_dir=self.package, raw={}), self.saved)
        self.assertEqual(sorted(p.name for p in (self.package / "files").iterdir()), ["buildings.bin", "headerE.bin", "road.bin"])
        self.assertEqual(json.loads((self.package / "map.json").read_text()), {"title": "Test", "border": ["1 2 3 0", "4 5 6 1"]})

    def test_lists_what_stands_on_the_border(self):
        found = finish.border_buildings((self.saved / "buildings.bin").read_bytes())
        self.assertEqual(found, ["small customs house", "medium customs house", "medium customs house"])

    def test_stops_when_the_folder_is_not_a_saved_map(self):
        with self.assertRaises(SystemExit):
            finish.run(SimpleNamespace(package_dir=self.package, raw={}), self.saved.parent)
        self.assertTrue((self.package / "files" / "old.bin").exists())


if __name__ == "__main__":
    unittest.main()
