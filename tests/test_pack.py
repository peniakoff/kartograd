import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace

from kartograd import __main__, __version__
from kartograd.config import ROOT


class PackTests(unittest.TestCase):
    def test_an_old_package_gets_the_current_installer_and_licences(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / "package"
            (package / "files").mkdir(parents=True)
            (package / "install.ps1").write_text("old")
            __main__._pack(SimpleNamespace(id="test", build_dir=Path(folder), package_dir=package))
            with zipfile.ZipFile(Path(folder) / f"kartograd-test-{__version__}.zip") as archive:
                for name, source in (("install.ps1", "tools/install.ps1"), ("LICENSE", "LICENSE"), ("NOTICE.md", "NOTICE.md")):
                    self.assertEqual(archive.read(name), (ROOT / source).read_bytes(), name)


if __name__ == "__main__":
    unittest.main()
