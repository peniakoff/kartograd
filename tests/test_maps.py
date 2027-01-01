import json
import unittest

from kartograd import config, fetch


class MapTests(unittest.TestCase):
    def test_every_map_is_valid_and_documented(self):
        folders = [path for path in (config.ROOT / "maps").iterdir() if path.is_dir()]
        self.assertTrue(folders)
        for folder in folders:
            with self.subTest(folder.name):
                self.assertEqual(config.load(folder.name).id, folder.name)
                self.assertTrue((folder / "README.md").is_file())
                self.assertTrue((folder / "preview.jpg").is_file())

    def test_problems_are_reported(self):
        raw = json.loads((config.ROOT / "maps" / "sudety" / "map.json").read_text(encoding="utf-8"))
        self.assertEqual(config.validate(raw), [])
        for change in ({"title": "Śląsk"}, {"title": "x" * 25}, {"sea_floor": 1}, {"vertical_scale": 0}, {"rivers": {"Odra": 5}}):
            self.assertEqual(len(config.validate(raw | change)), 1, change)

    def test_tile_names_on_all_hemispheres(self):
        self.assertEqual(fetch.cover_tiles((50.2, 15.2, 51.3, 16.9)), ["N48E015", "N51E015"])
        self.assertEqual(fetch.cover_tiles((-1.5, -1.5, -0.5, -0.5)), ["S03W003"])
        self.assertIn("Copernicus_DSM_COG_10_S02_00_W002_00_DEM", fetch.dem_tiles((-1.5, -1.5, -0.5, -0.5)))


if __name__ == "__main__":
    unittest.main()
