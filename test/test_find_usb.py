import os
import sys
import tempfile
import unittest
from unittest import mock

import usb.core
import usb.libloader

sys.path.append(".")

from silhouette import Graphtec


class TestFindUsb(unittest.TestCase):
    def find(self, backend):
        with mock.patch.object(Graphtec, "sys_platform", "linux"), \
             mock.patch("usb.backend.libusb1.get_backend", return_value=backend), \
             mock.patch("usb.core.find") as find:
            Graphtec.find_usb(idVendor=0x0b4d)
        return find

    def test_selects_libusb1_when_available(self):
        backend = object()
        self.find(backend).assert_called_once_with(backend=backend, idVendor=0x0b4d)

    def test_leaves_the_choice_to_pyusb_without_libusb1(self):
        self.find(None).assert_called_once_with(backend=None, idVendor=0x0b4d)

    def test_explains_a_missing_backend(self):
        for platform, hint in (("linux", "Flatpak"), ("darwin", "brew install libusb")):
            with self.subTest(platform), \
                 mock.patch.object(Graphtec, "sys_platform", platform), \
                 mock.patch("usb.backend.libusb1.get_backend", return_value=None), \
                 mock.patch("usb.core.find", side_effect=usb.core.NoBackendError("No backend available")), \
                 self.assertRaises(usb.core.NoBackendError) as raised:
                Graphtec.find_usb()
            self.assertIn("No backend available", str(raised.exception))
            self.assertIn(hint, str(raised.exception))


class TestFindUsbOnWindows(unittest.TestCase):
    # the names pyusb 1.3.1 looks for, in its order
    LIBUSB1 = ("usb-1.0", "libusb-1.0", "usb")
    LIBUSB0 = ("usb-0.1", "usb", "libusb0")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.system32 = os.path.join(tmp.name, "System32")
        self.syswow64 = os.path.join(tmp.name, "SysWOW64")
        os.mkdir(self.system32)
        os.mkdir(self.syswow64)
        self.start(mock.patch.object(Graphtec, "sys_platform", "win32"))
        self.start(mock.patch.object(Graphtec.ctypes, "CDLL", side_effect=self.load))

    def start(self, patcher):
        patcher.start()
        self.addCleanup(patcher.stop)

    def load(self, path):
        """A 64-bit Python: nothing in SysWOW64 loads."""
        if os.path.dirname(path) == self.syswow64:
            raise OSError("[WinError 193] %1 is not a valid Win32 application")

    def add(self, directory, name):
        path = os.path.join(directory, name)
        open(path, "w").close()
        return path

    def set_path(self, *directories):
        self.start(mock.patch.dict(os.environ, PATH=os.pathsep.join(directories)))

    def find(self):
        """Run find_usb() with backends that return the DLL they would load."""
        def backend(candidates):
            return lambda find_library: usb.libloader.locate_library(candidates, find_library)
        with mock.patch("usb.backend.libusb1.get_backend", side_effect=backend(self.LIBUSB1)), \
             mock.patch("usb.backend.libusb0.get_backend", side_effect=backend(self.LIBUSB0)), \
             mock.patch("usb.core.find", side_effect=lambda backend, **kwargs: backend):
            return Graphtec.find_usb(idVendor=0x0b4d)

    def test_skips_dlls_that_do_not_load(self):
        # the setup from issue #349, with either folder first on PATH
        self.add(self.syswow64, "usb.dll")
        self.add(self.syswow64, "libusb0.dll")
        libusb0 = self.add(self.system32, "libusb0.dll")
        for path in ((self.system32, self.syswow64), (self.syswow64, self.system32)):
            with self.subTest(path):
                self.set_path(*path)
                self.assertEqual(self.find(), libusb0)

    def test_ignores_an_unrelated_usb_dll_that_loads(self):
        self.add(self.system32, "usb.dll")
        libusb0 = self.add(self.system32, "libusb0.dll")
        self.set_path(self.system32)
        self.assertEqual(self.find(), libusb0)

    def test_prefers_libusb1(self):
        self.add(self.system32, "libusb0.dll")
        libusb1 = self.add(self.system32, "libusb-1.0.dll")
        self.set_path(self.system32)
        self.assertEqual(self.find(), libusb1)

    def test_names_the_dlls_that_do_not_load(self):
        libusb0 = self.add(self.syswow64, "libusb0.dll")
        self.set_path(self.syswow64)
        with self.assertRaises(usb.core.NoBackendError) as raised:
            self.find()
        self.assertIn("No backend available", str(raised.exception))
        self.assertIn(libusb0 + ": [WinError 193]", str(raised.exception))

    def test_says_when_there_is_no_dll(self):
        self.set_path(self.system32)
        with self.assertRaises(usb.core.NoBackendError) as raised:
            self.find()
        self.assertIn("No libusb0.dll or libusb-1.0.dll was found", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
