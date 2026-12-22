import sys
import unittest
from unittest import mock

sys.path.append(".")

from silhouette import Graphtec


class TestFindUsb(unittest.TestCase):
    def find(self, backend):
        with mock.patch("usb.backend.libusb1.get_backend", return_value=backend), \
             mock.patch("usb.core.find") as find:
            Graphtec.find_usb(idVendor=0x0b4d)
        return find

    def test_selects_libusb1_when_available(self):
        backend = object()
        self.find(backend).assert_called_once_with(backend=backend, idVendor=0x0b4d)

    def test_leaves_the_choice_to_pyusb_without_libusb1(self):
        self.find(None).assert_called_once_with(backend=None, idVendor=0x0b4d)


if __name__ == "__main__":
    unittest.main()