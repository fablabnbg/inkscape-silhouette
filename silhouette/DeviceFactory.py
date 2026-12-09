"""Known device identities and protocol capabilities.

Device definitions are in USB scan order. Bluetooth pattern priority is
independent of scan order. Hardware is represented by device definitions,
including unknown and dry-run devices.
"""

import os
import re
import sys
import time
from typing import NamedTuple

from silhouette.BLETransport import BLETransport
from silhouette.Transport import BluetoothTransport, USBTransport

usb_reset_needed = False  # https://github.com/fablabnbg/inkscape-silhouette/issues/10

sys.path.append(os.path.dirname(os.path.abspath(__file__)) + '/pyusb-1.0.2')      # have a pyusb fallback

sys_platform = sys.platform.lower()
if sys_platform.startswith("win"):
    import usb.core
elif sys_platform.startswith("darwin"):
    import usb.core
    import usb1

    usb1ctx = usb1.USBContext()
else:  # if sys_platform.startswith('linux'):
    try:
        import usb.core  # where???
    except Exception as e:
        try:
            import libusb1 as usb
        except Exception as e1:
            try:
                import usb
            except Exception as e2:
                print(
                    """The python usb module could not be found. Try
\t sudo zypper in python-usb \t\t# if you run SUSE
\t sudo apt-get install python-usb   \t\t# if you run Ubuntu


""",
                    file=sys.stderr,
                )
                raise e2

try:
    try:
        usb_vi = usb.version_info[0]
        usb_vi_str = str(usb.version_info)
    except AttributeError:
        usb_vi = 0
        if sys_platform.startswith("win"):
            usb_vi = 1
            pass  # windows does not seem to detect the usb.version , gives attribute error. Other tests of pyusb work, pyusb is installed.
        usb_vi_str = "unknown"

    if usb_vi < 1:
        print(
            f"""Your python usb module appears to be {usb_vi_str} -- We need version 1.x
For Debian 8 try:
  echo > /etc/apt/sources.list.d/backports.list 'deb http://ftp.debian.org debian jessie-backports main
  apt-get update
  apt-get -t jessie-backports install python-usb


For Ubuntu 14.04try:
  pip install pyusb --upgrade


""",
            file=sys.stderr,
        )
        sys.exit(0)
except NameError:
    pass  # on OS X usb.version_info[0] will always fail as libusb1 is being used


VENDOR_ID_GRAPHTEC = 0x0b4d
VENDOR_ID_CAMEO5ALPHA = 0x3844

PRODUCT_ID_CC200_20 = 0x110A
PRODUCT_ID_CC300_20 = 0x111A
PRODUCT_ID_SILHOUETTE_SD_1 = 0x111C
PRODUCT_ID_SILHOUETTE_SD_2 = 0x111D
PRODUCT_ID_SILHOUETTE_CAMEO = 0x1121
PRODUCT_ID_SILHOUETTE_CAMEO2 = 0x112B
PRODUCT_ID_SILHOUETTE_CAMEO3 = 0x112F
PRODUCT_ID_SILHOUETTE_CAMEO4 = 0x1137
PRODUCT_ID_SILHOUETTE_CAMEO4PLUS = 0x1138
PRODUCT_ID_SILHOUETTE_CAMEO4PRO = 0x1139
PRODUCT_ID_SILHOUETTE_CAMEO5 = 0x1140
PRODUCT_ID_SILHOUETTE_CAMEO5PLUS = 0x1141
PRODUCT_ID_SILHOUETTE_CAMEO_PRO_MK_II = 0x1146
PRODUCT_ID_SILHOUETTE_CAMEO5ALPHA = 0x0001
PRODUCT_ID_SILHOUETTE_CAMEO5ALPHA_PLUS = 0x0002
PRODUCT_ID_SILHOUETTE_PORTRAIT = 0x1123
PRODUCT_ID_SILHOUETTE_PORTRAIT2 = 0x1132
PRODUCT_ID_SILHOUETTE_PORTRAIT3 = 0x113A
PRODUCT_ID_SILHOUETTE_PORTRAIT4 = 0x113F


class DeviceDefinition(NamedTuple):
    vendor_id: int | None = None
    product_id: int | None = None
    name: str = ""
    width_mm: float | None = None
    length_mm: float | None = None
    margin_left_mm: float | None = None
    margin_top_mm: float | None = None
    regmark: bool | None = None
    quadregmarks: bool | None = None
    max_pressure: int | None = None
    cameo4: bool = False
    cameo3_on: bool = False
    two_tools: bool = False
    autoblade_depth: bool = False
    bluetooth_patterns: tuple = ()



# CAUTION: keep hardware entries in sync with sendto_silhouette.inx.
# Bluetooth patterns are (global priority, regex) pairs.
DEVICE_TABLE = [
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_PORTRAIT,
        name='Silhouette_Portrait',
        width_mm=206,
        length_mm=3000,
        regmark=True,
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_PORTRAIT2,
        name='Silhouette_Portrait2',
        width_mm=203,
        length_mm=3000,
        regmark=True,
        autoblade_depth=True,
        bluetooth_patterns=((11, r'PORTRAIT ?2'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_PORTRAIT3,
        name='Silhouette_Portrait3',
        width_mm=203,
        length_mm=18290,
        regmark=True,
        cameo4=True,
        cameo3_on=True,
        autoblade_depth=True,
        bluetooth_patterns=((10, r'PORTRAIT ?3'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_PORTRAIT4,
        name='Silhouette_Portrait4',
        width_mm=216,
        length_mm=18290,
        regmark=True,
        cameo4=True,
        cameo3_on=True,
        autoblade_depth=True,
        bluetooth_patterns=((9, r'PORTRAIT ?4'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_CAMEO_PRO_MK_II,
        name='Silhouette_Cameo_Pro_MK-II',
        width_mm=609,
        length_mm=18290,
        regmark=True,
        quadregmarks=True,
        cameo4=True,
        cameo3_on=True,
        two_tools=True,
        autoblade_depth=True,
        bluetooth_patterns=((4, 'CAMEO PRO MARK2'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_CAMEO,
        name='Silhouette_Cameo',
        width_mm=304,
        length_mm=3000,
        margin_left_mm=9.0,
        margin_top_mm=1.0,
        regmark=True,
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_CAMEO2,
        name='Silhouette_Cameo2',
        width_mm=304,
        length_mm=3000,
        margin_left_mm=0.0,
        margin_top_mm=0.0,
        regmark=True,
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_CAMEO3,
        name='Silhouette_Cameo3',
        width_mm=304.8,
        length_mm=3000,
        margin_left_mm=0.0,
        margin_top_mm=0.0,
        regmark=True,
        cameo3_on=True,
        two_tools=True,
        autoblade_depth=True,
        bluetooth_patterns=((8, r'CAMEO ?3'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_CAMEO4,
        name='Silhouette_Cameo4',
        width_mm=304.8,
        length_mm=3000,
        margin_left_mm=0.0,
        margin_top_mm=0.0,
        regmark=True,
        cameo4=True,
        cameo3_on=True,
        two_tools=True,
        autoblade_depth=True,
        bluetooth_patterns=((7, r'CAMEO ?4'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_CAMEO4PLUS,
        name='Silhouette_Cameo4_Plus',
        width_mm=372,
        length_mm=3000,
        margin_left_mm=0.0,
        margin_top_mm=0.0,
        regmark=True,
        cameo4=True,
        cameo3_on=True,
        two_tools=True,
        autoblade_depth=True,
        bluetooth_patterns=((5, 'CAMEO 4 PLUS'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_CAMEO4PRO,
        name='Silhouette_Cameo4_Pro',
        width_mm=600,
        length_mm=3000,
        margin_left_mm=0.0,
        margin_top_mm=0.0,
        regmark=True,
        cameo4=True,
        cameo3_on=True,
        two_tools=True,
        autoblade_depth=True,
        bluetooth_patterns=((6, 'CAMEO 4 PRO'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_CAMEO5,
        name='Silhouette_Cameo5',
        width_mm=330.2,
        length_mm=3000,
        margin_left_mm=0.0,
        margin_top_mm=0.0,
        regmark=True,
        cameo4=True,
        cameo3_on=True,
        two_tools=True,
        autoblade_depth=True,
        bluetooth_patterns=((3, 'CAMEO 5'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_CAMEO5PLUS,
        name='Silhouette_Cameo5_Plus',
        width_mm=372,
        length_mm=3000,
        margin_left_mm=0.0,
        margin_top_mm=0.0,
        regmark=True,
        cameo4=True,
        cameo3_on=True,
        two_tools=True,
        autoblade_depth=True,
        bluetooth_patterns=((2, 'CAMEO 5 PLUS'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_CAMEO5ALPHA,
        product_id=PRODUCT_ID_SILHOUETTE_CAMEO5ALPHA,
        name='Silhouette_Cameo5_Alpha',
        width_mm=330.2,
        length_mm=3000,
        margin_left_mm=0.0,
        margin_top_mm=0.0,
        regmark=True,
        quadregmarks=True,
        max_pressure=40,
        cameo4=True,
        cameo3_on=True,
        two_tools=True,
        autoblade_depth=True,
        bluetooth_patterns=((1, 'CAMEO 5 ALPHA'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_CAMEO5ALPHA,
        product_id=PRODUCT_ID_SILHOUETTE_CAMEO5ALPHA_PLUS,
        name='Silhouette_Cameo5_Alpha_Plus',
        width_mm=372,
        length_mm=3000,
        margin_left_mm=0.0,
        margin_top_mm=0.0,
        regmark=True,
        quadregmarks=True,
        max_pressure=40,
        cameo4=True,
        cameo3_on=True,
        two_tools=True,
        autoblade_depth=True,
        bluetooth_patterns=((0, 'CAMEO 5 ALPHA PLUS'),),
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_CC200_20,
        name='Craft_Robo_CC200-20',
        width_mm=200,
        length_mm=1000,
        regmark=True,
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_CC300_20,
        name='Craft_Robo_CC300-20',
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_SD_1,
        name='Silhouette_SD_1',
    ),
    DeviceDefinition(
        vendor_id=VENDOR_ID_GRAPHTEC,
        product_id=PRODUCT_ID_SILHOUETTE_SD_2,
        name='Silhouette_SD_2',
    ),
]




BLUETOOTH_NAME_TO_PRODUCT_ID = [
    (pattern, product_id)
    for priority, pattern, product_id in sorted(
        (priority, pattern, entry.product_id)
        for entry in DEVICE_TABLE
        for priority, pattern in entry.bluetooth_patterns
    )
]

def _hardware_by_product_id(product_id):
    """Return the first product ID match, regardless of vendor (legacy behavior)."""
    for definition in DEVICE_TABLE:
        if definition.product_id == product_id:
            return definition
    return None

def _match_bluetooth_hardware(model_string):
    """Match regexes in global priority order against a normalized model string."""
    if not model_string:
        return None
    needle = model_string.strip().upper()
    for pattern, product_id in BLUETOOTH_NAME_TO_PRODUCT_ID:
        if re.search(pattern, needle):
            return _hardware_by_product_id(product_id)
    return None



class ConnectionResult(NamedTuple):
    """The caller owns the transport; dev is its borrowed raw USB device.

    Close the transport on success (USB close remains a no-op). Transport connect
    implementations release partial connections on failure. Transcripts are never
    owned by the factory.
    """

    transport: object
    hardware: DeviceDefinition | None
    dev: object
    firmware_label: str | None = None


def connection_kind(
    bluetooth_le=False,
    bluetooth_name=None,
    bluetooth_identifier=None,
    bluetooth_addr=None,
):
    if bluetooth_le or bluetooth_name is not None or bluetooth_identifier is not None:
        return "ble"
    if bluetooth_addr is not None:
        return "bluetooth"
    return "usb"


class DeviceConnectionFactory:
    """Open byte transports without issuing protocol queries."""
    hardware: DeviceDefinition|None
    def __init__(self, log, dry_run=False):
        self.log = log
        self.dry_run = dry_run
        self.hardware = None

    def find_usb_device(self):
        """Probe the USB bus for a known Graphtec/Silhouette device.

        Sets self.hardware, performs platform-specific initialization and returns
        the raw device (or None in a dry run without a device). The caller owns the
        returned device; on macOS a failed interface claim closes the handle."""
        dev = None

        for definition in DEVICE_TABLE:
            try:
                if sys_platform.startswith("win"):
                    print(
                        "device lookup under windows not tested. Help adding code!",
                        file=self.log,
                    )
                    dev = usb.core.find(
                        idVendor=definition.vendor_id, idProduct=definition.product_id
                    )

                elif sys_platform.startswith("darwin"):
                    dev = usb1ctx.openByVendorIDAndProductID(
                        definition.vendor_id, definition.product_id
                    )

                else:  # linux
                    dev = usb.core.find(
                        idVendor=definition.vendor_id, idProduct=definition.product_id
                    )
            except usb.core.NoBackendError:
                dev = None
            if dev:
                self.hardware = definition
                break

        if dev is None:
            try:
                if sys_platform.startswith("win"):
                    print("device fallback under windows not tested. Help adding code!", file=self.log)
                    dev = usb.core.find(idVendor=VENDOR_ID_GRAPHTEC)
                    self.hardware = DeviceDefinition(
                        name=f"Unknown Graphtec device 0x{dev.idProduct:04x}" if dev else "Unknown Graphtec device",
                        product_id=dev.idProduct if dev else None,
                        vendor_id=dev.idVendor if dev else None,
                    )

                elif sys_platform.startswith("darwin"):
                    print("device fallback under macosx not implemented. Help adding code!", file=self.log)

                else:  # linux
                    dev = usb.core.find(idVendor=VENDOR_ID_GRAPHTEC)
                    self.hardware = DeviceDefinition(
                        name=f"Unknown Graphtec device  0x{dev.idProduct:04x}" if dev else "Unknown Graphtec device ",
                        product_id=dev.idProduct if dev else None,
                        vendor_id=dev.idVendor if dev else None,
                    )
            except usb.core.NoBackendError:
                dev = None

        if dev is None:
            if self.dry_run:
                print(
                    "No device detected; continuing dry run with dummy device",
                    file=self.log,
                )
                self.hardware = DeviceDefinition(name="Crashtest Dummy Device")
                return None
            else:
                msg = ""
                try:
                    for dev in usb.core.find(find_all=True):
                        msg += f"({dev.idVendor:04x},{dev.idProduct:04x}) "
                except NameError:
                    msg += "unable to list devices on OS X"
                raise ValueError(f"""No Graphtec Silhouette devices found.
Check USB and Power.
Devices: {msg}""")

        try:
            try:
                dev_bus = dev.bus
            except:
                dev_bus = -1

            try:
                dev_addr = dev.address
            except:
                dev_addr = -1

            print(
                f"{self.hardware.name!s} found on usb bus={int(dev_bus)} addr={int(dev_addr)}",
                file=self.log,
            )

            if sys_platform.startswith("win"):
                print(
                    "device init under windows not implemented. Help adding code!",
                    file=self.log,
                )

            elif sys_platform.startswith("darwin"):
                dev.claimInterface(0)
                # usb_enpoint = 1
                # dev.bulkWrite(usb_endpoint, data)

            else:  # linux
                try:
                    if dev.is_kernel_driver_active(0):
                        print(
                            "is_kernel_driver_active(0) returned nonzero", file=self.log
                        )
                        if dev.detach_kernel_driver(0):
                            print(
                                "detach_kernel_driver(0) returned nonzero",
                                file=self.log,
                            )
                except usb.core.USBError as e:
                    print("usb.core.USBError:", e, file=self.log)
                    if e.errno == 13:
                        msg = f"""
If you are not running as root, this might be a udev issue.
Try a file /etc/udev/rules.d/99-graphtec-silhouette.rules
with the following example syntax:
SUBSYSTEM=="usb", ATTR{{idVendor}}=="{self.hardware.vendor_id:04x}", ATTR{{idProduct}}=="{self.hardware.product_id:04x}", MODE="666"

Then run 'sudo udevadm trigger' to load this file.

Alternatively, you can add yourself to group 'lp' and logout/login."""
                        print(msg, file=self.log)
                        print(msg, file=sys.stderr)
                    sys.exit(0)

                if usb_reset_needed:
                    for i in range(5):
                        try:
                            dev.reset()
                            break
                        except usb.core.USBError as e:
                            print("reset failed: ", e, file=self.log)
                            print("retrying reset in 5 sec", file=self.log)
                            time.sleep(5)

                try:
                    dev.set_configuration()
                    dev.set_interface_altsetting()  # Probably not really necessary.
                except usb.core.USBError:
                    pass
        except BaseException:
            if sys_platform.startswith("darwin"):
                try:
                    dev.close()
                except BaseException:
                    pass
            raise

        return dev

    def connect(
        self,
        bluetooth_le=False,
        bluetooth_name=None,
        bluetooth_identifier=None,
        bluetooth_addr=None,
        bluetooth_channel=None,
    ):
        kind = connection_kind(
            bluetooth_le, bluetooth_name, bluetooth_identifier, bluetooth_addr
        )
        if kind == "usb":
            dev = self.find_usb_device()
            if dev is None:
                return ConnectionResult(None, self.hardware, None)
            try:
                # need_interface probably never needed, but harmful on some versions of usb.core
                transport = USBTransport(dev, need_interface=False)
            except BaseException:
                if sys_platform.startswith("darwin") and hasattr(dev, "close"):
                    try:
                        dev.close()
                    except BaseException:
                        pass
                raise
            return ConnectionResult(transport, self.hardware, dev)

        selector = (
            bluetooth_identifier or bluetooth_name or "a Silhouette cutter"
            if kind == "ble"
            else bluetooth_addr
        )
        label = "Bluetooth LE" if kind == "ble" else "Bluetooth"
        try:
            if kind == "ble":
                transport = BLETransport.connect(
                    name=bluetooth_name,
                    identifier=bluetooth_identifier,
                    name_filter=lambda name: _match_bluetooth_hardware(name) is not None,
                )
            else:
                transport = BluetoothTransport.connect(
                    bluetooth_addr, bluetooth_channel
                )
        except Exception as e:
            if self.dry_run:
                print(
                    f"{label} connect to {selector!s} failed ({e!s}); continuing dry run with dummy device",
                    file=self.log,
                )
                return ConnectionResult(
                    None, DeviceDefinition(name="Crashtest Dummy Device"), None
                )
            raise ValueError(
                f"Could not open {label} connection to {selector!s}: {e!s}"
            )
        return ConnectionResult(transport, None, None, label)

    def identify_bluetooth(self, model, label, location):
        """Identify a connected cutter using the protocol firmware query."""
        hardware = _match_bluetooth_hardware(model)
        if hardware is not None:
            print(
                f"{hardware.name!s} (firmware '{model!s}') connected on {location!s}",
                file=self.log,
            )
        else:
            name = f"Unknown {label} Graphtec device"
            if model:
                name += f" ({model.strip()!s})"
            hardware = DeviceDefinition(name=name)
            print(
                f"""Connected to unrecognized {label} device (firmware '{model!s}') on {location!s};
use --force_hardware to select the model.""",
                file=self.log,
            )
        return hardware
