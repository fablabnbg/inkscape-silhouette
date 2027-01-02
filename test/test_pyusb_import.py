import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

HINTS = {
    "win32": ["inkscape-silhouette-winpackage"],
    "darwin": ["./install_osx.sh"],
    "linux": ["apt install python3-usb", "zypper in python3-usb", "dnf install python3-pyusb", "pacman -S python-pyusb"],
    "freebsd15": ["pkg install devel/py-pyusb"],
}


class TestPyusbImport(unittest.TestCase):
    def import_without(self, module, platform):
        # None in sys.modules makes the import fail, also when the module is installed.
        # The transports are imported first, because they need the real sys.platform.
        code = (f"import sys; sys.modules['{module}'] = None; import silhouette.Transport, silhouette.BLETransport; "
                f"sys.platform = '{platform}'; import silhouette.Graphtec")
        return subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True)

    def check(self, module, platform, hints):
        result = self.import_without(module, platform)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("'pyusb' could not be found", result.stderr)
        self.assertIn("ModuleNotFoundError", result.stderr)
        for hint in hints:
            self.assertIn(hint, result.stderr)

    def test_missing_pyusb_is_explained(self):
        self.check("usb", sys.platform, [])
        for platform, hints in HINTS.items():
            with self.subTest(platform=platform):
                self.check("usb", platform, hints)

    def test_missing_libusb1_is_explained_on_macos(self):
        self.check("usb1", "darwin", HINTS["darwin"])


if __name__ == "__main__":
    unittest.main()
