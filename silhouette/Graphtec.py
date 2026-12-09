# (c) 2013,2014 jw@suse.de
# (c) 2016 juewei@fabmail.org
# (c) 2016 Alexander Wenger
# (c) 2017 Johann Gail
#
# Distribute under GPLv2 or ask.
#
# Driver for a Graphtec Silhouette Cameo plotter.
# modeled after https://github.com/nosliwneb/robocut.git
# https://github.com/pmonta/gerber2graphtec/blob/master/file2graphtec
#
# Native resolution of the plotter is 0.05mm -- All movements are integer multiples of this.
#
# 2015-06-04, juewei@fabmail.org using print_function. added wait_for_ready().
#             plot(bboxonly=None) is now the special case for not doing anything. False is normal plot.
# 2015-06-05  Renamed cut_bbox() to find_bbox(). It does not cut anything.
# 2015-06-06  refactored plot_cmds() from plot().
# 2016-05-16  no reset per default, this helps usbip.
# 2016-05-21  detect python-usb < 1.0 and give instructions.
# 2017-04-20  Adding Cameo3 USB IDs
# 2020-06-    Adding Cameo4 and refactor code
# 2021-06-03  Adding Cameo4 Pro
# 2021-06-05  Allow commands to be transcribed to file, for later (re-)sending
# 2025-06-30  Add Portrait4 and matching 8.5x12 cutting mat definition
# 2026-12-09  (mr_sven) Refactor whole Graphtec class and split factory/proto/app-level

import re
import sys

# Compatibility aliases for existing Graphtec patch points.
from silhouette.GraphtecProtocol import GraphtecProtocol
from silhouette.JobControl import JobCancelled

# taken from
#  robocut/CutDialog.ui
#  robocut/CutDialog.cpp

MEDIA = [
# CAUTION: keep in sync with sendto_silhouette.inx
# media, pressure, speed, depth, cap-color, name
  (300, None, None, None,  "custom", "Custom"),
  (100,   27,   10,    1,  "yellow", "Card without Craft Paper Backing"),
  (101,   27,   10,    1,  "yellow", "Card with Craft Paper Backing"),
  (102,   10,    5,    1,  "blue",   "Vinyl Sticker"),
  (106,   14,   10,    1,  "blue",   "Film Labels"),
  (111,   27,   10,    1,  "yellow", "Thick Media"),
  (112,    2,   10,    1,  "blue",   "Thin Media"),
  (113,   18,   10, None,  "pen",    "Pen"),
  (120,   30,   10,    1,  "blue",   "Bond Paper 13-28 lbs (105g)"),
  (121,   30,   10,    1,  "yellow", "Bristol Paper 57-67 lbs (145g)"),
  (122,   30,   10,    1,  "yellow", "Cardstock 40-60 lbs (90g)"),
  (123,   30,   10,    1,  "yellow", "Cover 40-60 lbs (170g)"),
  (124,    1,   10,    1,  "blue",   "Film, Double Matte Translucent"),
  (125,    1,   10,    1,  "blue",   "Film, Vinyl With Adhesive Back"),
  (126,    1,   10,    1,  "blue",   "Film, Window With Kling Adhesive"),
  (127,   30,   10,    1,  "red",    "Index 90 lbs (165g)"),
  (128,   20,   10,    1,  "yellow", "Inkjet Photo Paper 28-44 lbs (70g)"),
  (129,   27,   10,    1,  "red",    "Inkjet Photo Paper 45-75 lbs (110g)"),
  (130,   30,    3,    1,  "red",    "Magnetic Sheet"),
  (131,   30,   10,    1,  "blue",   "Offset 24-60 lbs (90g)"),
  (132,    5,   10,    1,  "blue",   "Print Paper Light Weight"),
  (133,   25,   10,    1,  "yellow", "Print Paper Medium Weight"),
  (134,   20,   10,    1,  "blue",   "Sticker Sheet"),
  (135,   20,   10,    1,  "red",    "Tag 100 lbs (275g)"),
  (136,   30,   10,    1,  "blue",   "Text Paper 24-70 lbs (105g)"),
  (137,   30,   10,    1,  "yellow", "Vellum Bristol 57-67 lbs (145g)"),
  (138,   30,   10,    1,  "blue",   "Writing Paper 24-70 lbs (105g)"),
]

CAMEO_MATS = {
  'no_mat':           ('0', False, False),
  'cameo_12x12':      ('1',    12,    12),
  'cameo_12x24':      ('2',    24,    12),
  'portrait_8x12':    ('3',    12,     8),
  'cameo_plus_15x15': ('8',    15,    15),
  'cameo_pro_24x24':  ('9',    24,    24),
  'portrait_8_5x12':  ('11',   12,   8.5)
}

from silhouette.DeviceFactory import (
    DEVICE,
    PRODUCT_ID_SILHOUETTE_CAMEO3,
    PRODUCT_ID_SILHOUETTE_PORTRAIT2,
    DeviceConnectionFactory,
    has_capability,
    sys_platform,
)
from silhouette.GraphtecProtocol import (
    CMD_ENQ,
    CMD_EOT,
    CMD_ETX,
    CMD_NAK,
    _inch_2_SU,
    _mm_2_SU,
)

### Response codes
RESP_READY    = b'0'
RESP_MOVING   = b'1'
RESP_UNLOADED = b'2'
RESP_PAUSED   = b'3'
RESP_CANCELLED = b'4'
RESP_DECODING = {
    RESP_READY:    'ready',
    RESP_MOVING:   'moving',
    RESP_UNLOADED: 'unloaded',
    RESP_PAUSED:   'paused',
    RESP_CANCELLED: 'cancelled'
}

SILHOUETTE_CAMEO4_TOOL_EMPTY = 0
SILHOUETTE_CAMEO4_TOOL_RATCHETBLADE = 1
SILHOUETTE_CAMEO4_TOOL_AUTOBLADE = 2
SILHOUETTE_CAMEO4_TOOL_DEEPCUTBLADE = 3
SILHOUETTE_CAMEO4_TOOL_KRAFTBLADE = 4
SILHOUETTE_CAMEO4_TOOL_ROTARYBLADE = 5
SILHOUETTE_CAMEO4_TOOL_PEN = 7
SILHOUETTE_CAMEO4_TOOL_ERROR = 255

def _bbox_extend(bb, x, y):
    # The coordinate system origin is in the top lefthand corner.
    # Downwards and rightwards we count positive. Just like SVG or HPGL.
    # Thus lly is a higher number than ury
    if not "llx" in bb or x < bb["llx"]:
        bb["llx"] = x
    if not "urx" in bb or x > bb["urx"]:
        bb["urx"] = x
    if not "lly" in bb or y > bb["lly"]:
        bb["lly"] = y
    if not "ury" in bb or y < bb["ury"]:
        bb["ury"] = y


class SilhouetteCameoTool:
    toolholder: int

    def __init__(self, toolholder: int = 1):
        self.toolholder = toolholder

    def select(self) -> str:
        """select tool command"""
        return f"J{self.toolholder}"

    def pressure(self, pressure: int) -> str:
        """set pressure command"""
        return f"FX{pressure},{self.toolholder}"

    def speed(self, speed: int) -> str:
        """set speed command"""
        return f"!{speed},{self.toolholder}"

    def depth(self, depth: int) -> str:
        """set depth command"""
        return f"TF{depth},{self.toolholder}"

    def cutter_offset(self, xmm: float, ymm: float) -> str:
        """set cutter offset command using mm"""
        return f"FC{_mm_2_SU(xmm)},{_mm_2_SU(ymm)},{self.toolholder}"

    def lift(self, lift: bool) -> str:
        """set lift command"""
        if lift:
            return f"FE1,{self.toolholder}"
        else:
            return f"FE0,{self.toolholder}"

    def sharpen_corners(self, start: int, end: int) -> list[str]:
        return [f"FF{start},0,{self.toolholder}", f"FF{start},{end},{self.toolholder}"]


class SilhouetteCameo(GraphtecProtocol):
    def __init__(
        self,
        log=sys.stderr,
        cmdfile=None,
        inc_queries=False,
        dry_run=False,
        progress_cb=None,
        force_hardware=None,
        bluetooth_addr=None,
        bluetooth_channel=None,
        bluetooth_le=False,
        bluetooth_name=None,
        bluetooth_identifier=None,
        job_control=None,
    ):
        """This initializer simply finds the first known device.
        The default paper alignment is left hand side for devices with known width
        (currently Cameo and Portrait). Otherwise it is right hand side.
        Use setup() to specify your needs.

        If bluetooth_addr is specified, the cutter is contacted over an RFCOMM
        Bluetooth connection at that MAC address (e.g. "00:1B:41:33:44:55")
        instead of being probed on USB. The model is then identified from the
        firmware version query (or from force_hardware). bluetooth_channel
        defaults to the standard RFCOMM channel used by these cutters.

        If bluetooth_le is true (or bluetooth_name/bluetooth_identifier is
        specified), the cutter is contacted over its BLE GATT service instead.
        bluetooth_name is the portable selector: macOS exposes a per-host UUID
        rather than the cutter's BLE MAC address. bluetooth_identifier is an
        optional platform-local override for selecting one discovered device.

        If cmdfile is specified, it is taken as a file-like object in which to
        record a transcript of all commands sent to the cutter. If inc_queries is
        True, then that transcript further includes all of the queries sent to
        the cutter (but not the responses read back). (The latter parameter
        inc_queries has no effect when cmdfile is unspecified or falsy.)

        If dry_run is True, no commands will be sent to the usb device. The device
        is still searched for and queries to it are allowed, as the responses
        might affect inkscape_silhouette's behavior during the dry run. (Note that
        we might be dumping information from the run for later use that depends
        on what device is being driven.) Of course, when dry_run is True, it is
        allowed that there be no device currently attached.

        The progress_cb is called with the following parameters:
        int(strokes_done), int(strikes_total), str(status_flags)
        The status_flags contain 't' when there was a (non-fatal) write timeout
        on the device.

        If job_control is specified (see silhouette.JobControl), the cut data
        sent by plot() can be paused or cancelled between two chunks. The
        chunks then cover at most job_chunk_mm of tool travel, so that the
        device reacts quickly even on long strokes.
        """
        self.leftaligned = False  # True: only works for DEVICE with known hardware.width_mm

        super().__init__(log, cmdfile, inc_queries, dry_run, progress_cb, job_control)
        self.job_control = job_control
        self.job_chunk_mm = 50.0
        dev = None
        self.margins_printed = None

        if self.dry_run:
            print("Dry run specified; no commands will be sent to cutter.", file=self.log)

        try:
            factory = DeviceConnectionFactory(self.log, self.dry_run)
            result = factory.connect(bluetooth_le, bluetooth_name, bluetooth_identifier, bluetooth_addr, bluetooth_channel)
            dev = result.dev
            self.transport = result.transport
            if result.hardware is not None:
                self.hardware = result.hardware
            if result.firmware_label is not None:
                model = None
                try:
                    model = self.get_version()
                except Exception as e:
                    print(f"{result.firmware_label} firmware version query failed: {e!s}", file=self.log)
                self.hardware = factory.identify_bluetooth(model, result.firmware_label, self.transport.location)

            for hardware in DEVICE:
                if hardware["name"] == force_hardware:
                    print(
                        f"NOTE: Overriding device from {self.hardware.get('name', 'None')} to {hardware['name']}",
                        file=self.log,
                    )
                    self.hardware = hardware
                    break

            self.dev = dev
            self.regmark = False  # not yet implemented. See robocut/Plotter.cpp:446
            if self.transport is None or "width_mm" in self.hardware:
                self.leftaligned = True
            self.enable_sw_clipping = True
            self.clip_fuzz = 0.05

        except BaseException:
            if self.transport is not None:
                transport, self.transport = self.transport, None
                try:
                    transport.close()
                except BaseException:
                    pass
            # USBTransport.close() is a no-op; a failed constructor must still
            # release the macOS libusb handle opened by the factory.
            if sys_platform.startswith("darwin") and dev is not None:
                try:
                    dev.close()
                except BaseException:
                    pass
            raise

    def __del__(self, *args):
        if getattr(self, "transport", None) is not None:
            self.transport.close()
        if self.commands:
            self.commands.close()

    def product_id(self):
        return self.hardware["product_id"] if "product_id" in self.hardware else None

    def supports_interrupts(self) -> bool:
        """True if the device can pause / resume / cancel buffered data."""
        return has_capability(self.product_id(), "cameo4")

    def status(self) -> str:
        """Query the device status. This can return one of the three strings
        'ready', 'moving', 'unloaded' or a raw (unknown) byte sequence."""

        # Status request.
        self.send_escape(CMD_ENQ, is_query=True)
        resp = b"None\x03"
        try:
            resp = self.read(timeout=5000)
        except OSError as e:
            print("read error in status():", e, file=self.log)
            pass
        if resp[-1] != CMD_ETX[0]:
            raise ValueError(f"status response not terminated with 0x03: {resp[-1]!s}")
        return str(RESP_DECODING.get(bytes(resp[:-1]), bytes(resp[:-1])))

    def get_tool_setup(self):
        """gets the type of the tools installed in Cameo 4"""

        if not has_capability(self.product_id(), "cameo4"):
            return "none"

        # tool setup request.
        self.send_escape(CMD_NAK, is_query=True)
        try:
            resp = self.read(timeout=1000)
            if len(resp) > 1:
                return resp[:-1].decode()
        except:
            pass
        return "none"

    def initialize(self):
        """Send the init command. Called by setup()."""
        # taken from robocut/Plotter.cpp:331 ff
        # Initialize plotter.
        try:
            self.send_escape(CMD_EOT)
        except Exception as e:
            raise ValueError(f"""Write Exception: {type(e)!s}, {e!s} errno={e.errno!s}

Failed to write the first 3 bytes. Permissions? inf-wizard?""")

        # Initial palaver
        print(f"Device Version: '{self.get_version()!s}'", file=self.log)

        # Additional commands seen in init by Silhouette Studio
        """
    # Get Upper Left Coords: 2 six digit numbers.
    resp = self.send_receive_command("[")
    if resp:
      # response '0,0'
      print("[: '%s'" % resp, file=self.log)

    # Get Lower Right Coordinates: 2 six digit numbers
    resp = self.send_receive_command("U")
    if resp:
      # response '20320,4120' max. usable print range?
      # response ' 20320,   3840' on Portrait
      print("U: '%s'" % resp, file=self.log)

    # Unknown: 1 five digit number. Maybe last speed set?
    resp = self.send_receive_command("FQ0")
    if resp:
      # response '10'
      # response '    5' on portrait
      print("FQ0: '%s'" % resp, file=self.log)

    # Unknown: 1 five digit number. Maybe last blade offset or last pressure?
    resp = self.send_receive_command("FQ2")
    if resp:
      # response '18'
      # response '   17' on portrait
      print("FQ2: '%s'" % resp, file=self.log)
    """

        if has_capability(self.product_id(), "cameo3_on"):
            # Unknown: 2 five digit numbers. Probably machine stored calibration offset of the regmark sensor optics
            resp = self.send_receive_command("TB71")
            if resp:
                # response '    0,    0' on portrait
                print(f"TB71: '{resp!s}'", file=self.log)
            # Unknown: 2 five digit numbers. Probably machine stored calibration factors of carriage and roller (carriage, roller / unit 1/100% i.e. 0.0001)
            resp = self.send_receive_command("FA")
            if resp:
                # response '    0,    0' on portrait
                print(f"FA: '{resp!s}'", file=self.log)

        # Silhouette Studio does not appear to issue this command when using a cameo 4
        if self.product_id() == PRODUCT_ID_SILHOUETTE_CAMEO3:
            resp = self.send_receive_command("TC")
            if resp:
                # response '0,0'
                print(f"TC: '{resp!s}'", file=self.log)

    def get_version(self):
        """Retrieve the firmware version string from the device."""
        return self.send_receive_command(b"FG", rx_timeout=10000)

    def set_boundary(self, top: int, left: int, bottom: int, right: int):
        """Sets boundary box"""
        self.send_command([f"\\{top},{left}", f"Z{bottom},{right}"])

    def set_cutting_mat(self, cuttingmat, mediawidth, mediaheight):
        """Setting Cutting mat only for Cameo 3 and 4

        Parameters
        ----------
            cuttingmat : any key in CAMEO_MATS or None
                type of the cutting mat
            mediawidth : float
                width of the media
            mediaheight : float
                height of the media
        """
        if not has_capability(self.product_id(), "cameo3_on"):
            return
        mat_command = "TG"

        matparms = CAMEO_MATS.get(cuttingmat, ("0", False, False))
        self.send_command(mat_command + matparms[0])

        # FNx, x = 0 seem to be some kind of reset, x = 1: plotter head moves to other
        # side of media (boundary check?), but next cut run will stall
        # TB50,x: x = 1 landscape mode, x = 0 portrait mode
        self.send_command(["FN0", "TB50,0"])

        if matparms[1]:
            # Note this does _not_ reproduce the \left,bot and Zright,top
            # commands emitted by Silhouette Studio (see ../Commands.md), although
            # it's close. Is that OK or are we creating potential (minor) problems?
            self.set_boundary(0, 0, _inch_2_SU(matparms[1]), _inch_2_SU(matparms[2]))
        else:
            bottom = _mm_2_SU(
                self.hardware["length_mm"]
                if "length_mm" in self.hardware
                else mediaheight
            )
            right = _mm_2_SU(
                self.hardware["width_mm"] if "width_mm" in self.hardware else mediawidth
            )
            self.set_boundary(0, 0, bottom, right)

    def setup(
        self,
        media=132,
        speed=None,
        pressure=None,
        toolholder=None,
        pen=None,
        cuttingmat=None,
        sharpencorners=False,
        sharpencorners_start=0.1,
        sharpencorners_end=0.1,
        autoblade=False,
        depth=None,
        sw_clipping=True,
        clip_fuzz=0.05,
        trackenhancing=False,
        bladediameter=0.9,
        landscape=False,
        leftaligned=None,
        mediawidth=210.0,
        mediaheight=297.0,
        skip_init=False,
    ):
        """Setup the Silhouette Device

        Parameters
        ----------
            media : int, optional
                range is [100..300], "Print Paper Light Weight". Defaults to 132.
            speed : int, optional
                range is [1..10] for Cameo3 and older,
                range is [1..30] for Cameo4. Defaults to None, from paper (132 -> 10).
            pressure : int, optional
                range is [1..33], Notice: Cameo runs trackenhancing if you select a pressure of 19 or more. Defaults to None, from paper (132 -> 5).
            toolholder : int, optional
                range is [1..2]. Defaults to 1.
            pen : bool, optional
                media dependent. Defaults to None.
            cuttingmat : Any key in CAMEO_MATS, optional
                setting the cutting mat. Defaults to None.
            sharpencorners : bool, optional
                Defaults to False.
            sharpencorners_start : float, optional
                Defaults to 0.1.
            sharpencorners_end : float, optional
                Defaults to 0.1.
            autoblade : bool, optional
                Defaults to False.
            depth : int, optional
                range is [0..10] Defaults to None.
            sw_clipping : bool, optional
                Defaults to True.
            clip_fuzz : float, optional
                Defaults to 1/20 mm, the device resolution
            trackenhancing : bool, optional
                Defaults to False.
            bladediameter : float, optional
                Defaults to 0.9.
            landscape : bool, optional
                Defaults to False.
            leftaligned : bool, optional
                Loaded media is aligned left(=True) or right(=False). Defaults to device dependant.
            mediawidth : float, optional
                Defaults to 210.0.
            mediaheight : float, optional
                Defaults to 297.0.
            skip_init : bool, optional
                Defaults to False.
        """

        if leftaligned is not None:
            self.leftaligned = leftaligned

        if not skip_init:
            self.initialize()

            self.set_cutting_mat(cuttingmat, mediawidth, mediaheight)

        if media is not None:
            if media < 100 or media > 300:
                media = 300

            # Silhouette Studio does not appear to issue this command
            if (
                not has_capability(self.product_id(), "cameo3_on")
                and not skip_init
            ):
                self.send_command(f"FW{int(media)}")

            if pen is None:
                if media == 113:
                    pen = True
                else:
                    pen = False
            for i in MEDIA:
                if i[0] == media:
                    print(
                        f"Media={int(media)}, cap='{i[4]!s}', name='{i[5]!s}'",
                        file=self.log,
                    )
                    if pressure is None:
                        pressure = i[1]
                    if speed is None:
                        speed = i[2]
                    if depth is None:
                        depth = i[3]
                    break

        if toolholder is None:
            toolholder = 1

        tool = SilhouetteCameoTool(toolholder)

        tool_setup = self.get_tool_setup()
        if tool_setup == "none":
            current_tool = None
        else:
            current_tool = int(tool_setup.split(",")[toolholder - 1])

        if has_capability(self.product_id(), "two_tools"):
            self.send_command(tool.select())

        print(f"toolholder: {toolholder}", file=self.log)

        # cameo 4 sets some parameters two times (force, acceleration, Cutter offset)
        if has_capability(self.product_id(), "cameo4"):
            if pressure is not None:
                if "max_pressure" in self.hardware:
                    if pressure > self.hardware["max_pressure"]:
                        pressure = self.hardware["max_pressure"]
                else:
                    if pressure > 33:
                        pressure = 33
                self.send_command(tool.pressure(pressure))
                print(f"pressure: {int(pressure)}", file=self.log)

                # on first connection acceleration is always set to 0
                self.send_command(self.acceleration_cmd(0))

            if speed is not None:
                if speed < 1:
                    speed = 1
                if speed > 30:
                    speed = 30
                self.send_command(tool.speed(speed))
                print(f"speed: {int(speed)}", file=self.log)

            # set cutter offset a first time (seems to always be 0mm x 0.05mm)
            self.send_command(tool.cutter_offset(0, 0.05))

            # lift tool between paths
            self.send_command(tool.lift(sharpencorners))

            if pen:
                self.send_command(tool.sharpen_corners(0, 0))
            else:
                # start and end for sharpen corners is transmitted in tenth of a millimeter NOT in SUs
                sharpencorners_start = int((sharpencorners_start + 0.05) * 10.0)
                sharpencorners_end = int((sharpencorners_end + 0.05) * 10.0)
                self.send_command(
                    tool.sharpen_corners(sharpencorners_start, sharpencorners_end)
                )

            # set pressure a second time (don't know why, just reproducing)
            if pressure is not None:
                if pressure < 1:
                    pressure = 1
                if pressure > 33:
                    pressure = 33
                self.send_command(tool.pressure(pressure))
                print(f"pressure: {int(pressure)}", file=self.log)
                self.send_command(self.acceleration_cmd(3))

            # set cutter offset a second time (this time with blade specific parameters)
            if pen:
                self.send_command(tool.cutter_offset(0, 0.05))
            else:
                self.send_command(tool.cutter_offset(bladediameter, 0.05))
        else:
            if speed is not None:
                if speed < 1:
                    speed = 1
                if speed > 10:
                    speed = 10
                if self.product_id() == PRODUCT_ID_SILHOUETTE_CAMEO3:
                    self.send_command(tool.speed(speed))
                else:
                    self.send_command(f"!{int(speed)}")
                print(f"speed: {int(speed)}", file=self.log)

            if pressure is not None:
                if pressure < 1:
                    pressure = 1
                if pressure > 33:
                    pressure = 33
                if self.product_id() == PRODUCT_ID_SILHOUETTE_CAMEO3:
                    self.send_command(tool.pressure(pressure))
                else:
                    self.send_command(f"FX{int(pressure)}")
                    # s.write(b"FX%d,0\x03" % pressure);       # oops, graphtecprint does it like this
                print(f"pressure: {int(pressure)}", file=self.log)

            if self.product_id() == PRODUCT_ID_SILHOUETTE_CAMEO3:
                if pen:
                    self.send_command(tool.cutter_offset(0, 0.05))

            if self.leftaligned:
                print("Loaded media is expected left-aligned.", file=self.log)
            else:
                print("Loaded media is expected right-aligned.", file=self.log)

            # Lift plotter head at sharp corners
            if self.product_id() == PRODUCT_ID_SILHOUETTE_CAMEO3:
                self.send_command(tool.lift(sharpencorners))

                if pen:
                    self.send_command(tool.sharpen_corners(0, 0))
                else:
                    # TODO: shouldn't be this also SU? why * 10 ?
                    sharpencorners_start = int((sharpencorners_start + 0.05) * 10.0)
                    sharpencorners_end = int((sharpencorners_end + 0.05) * 10.0)
                    self.send_command(
                        tool.sharpen_corners(sharpencorners_start, sharpencorners_end)
                    )

            # robocut/Plotter.cpp:393 says:
            # It is 0 for the pen, 18 for cutting. Default diameter of a blade is 0.9mm
            # C possible stands for curvature. Not that any of the other letters make sense...
            # C possible stands for circle.
            # This value is the circle diameter which is executed on direction changes on corners to adjust the blade.
            # Seems to be limited to 46 or 47. Values above does keep the last setting on the device.
            if self.product_id() == PRODUCT_ID_SILHOUETTE_CAMEO3:
                if not pen:
                    self.send_command(
                        [
                            tool.cutter_offset(0, 0.05),
                            tool.cutter_offset(bladediameter, 0.05),
                        ]
                    )
            else:
                if pen:
                    self.send_command("FC0")
                else:
                    self.send_command(f"FC{_mm_2_SU(bladediameter)}")

        if has_capability(self.product_id(), "autoblade_depth"):
            if autoblade and depth is not None:
                if current_tool not in (
                    None,
                    SILHOUETTE_CAMEO4_TOOL_AUTOBLADE,
                    SILHOUETTE_CAMEO4_TOOL_EMPTY,
                ):
                    print(
                        f"Expected the tool to be an AutoBlade, found {current_tool!s}. Not setting depth.",
                        file=self.log,
                    )
                elif toolholder != 1:
                    print(
                        f"AutoBlade depth can only be set for tool holder 1, not {toolholder!s}",
                        file=self.log,
                    )
                else:
                    if depth < 0:
                        depth = 0
                    if depth > 10:
                        depth = 10
                    if self.product_id() == PRODUCT_ID_SILHOUETTE_PORTRAIT2:
                        # On a Portrait 2, TF alone left the blade at the wrong depth;
                        # J1 sent just before it set the requested depth.
                        self.send_command(tool.select())
                    self.send_command(tool.depth(depth))
                    print(f"depth: {int(depth)}", file=self.log)

        self.enable_sw_clipping = sw_clipping
        self.clip_fuzz = clip_fuzz

        # if enabled, rollers three times forward and back.
        # needs a pressure of 19 or more, else nothing will happen
        if trackenhancing is not None and not skip_init:
            if trackenhancing:
                self.send_command("FY0")
            else:
                if has_capability(self.product_id(), "cameo3_on"):
                    pass
                else:
                    self.send_command("FY1")

        # FNx, x = 0 seem to be some kind of reset, x = 1: plotter head moves to other
        # side of media (boundary check?), but next cut run will stall
        # TB50,x: x = 1 landscape mode, x = 0 portrait mode
        if not skip_init:
            if has_capability(self.product_id(), "cameo3_on"):
                pass
            else:
                if landscape is not None:
                    if landscape:
                        self.send_command(["FN0", "TB50,1"])
                    else:
                        self.send_command(["FN0", "TB50,0"])

                # Don't lift plotter head between paths
                self.send_command("FE0,0")

    def find_bbox(self, cut):
        """Find the bounding box of the cut, returns (xmin,ymin,xmax,ymax)"""
        bb = {}
        for path in cut:
            for pt in path:
                _bbox_extend(bb, pt[0], pt[1])
        return bb

    def flip_cut(self, cut):
        """this returns a flipped copy of the cut about the y-axis,
        keeping min and max values as they are."""
        bb = self.find_bbox(cut)
        new_cut = []
        for path in cut:
            new_path = []
            for pt in path:
                new_path.append((pt[0], bb["lly"] + bb["ury"] - pt[1]))
            new_cut.append(new_path)
        return new_cut

    def mirror_cut(self, cut):
        """this returns a mirrored copy of the cut about the x-axis,
        keeping min and max values as they are."""
        bb = self.find_bbox(cut)
        new_cut = []
        for path in cut:
            new_path = []
            for pt in path:
                new_path.append((bb["llx"] + bb["urx"] - pt[0], pt[1]))
            new_cut.append(new_path)
        return new_cut

    def acceleration_cmd(self, acceleration: int) -> str:
        """TJa"""
        return f"TJ{acceleration}"

    def move_mm_cmd(self, mmy: float, mmx: float) -> str:
        """My,x"""
        return f"M{_mm_2_SU(mmy)},{_mm_2_SU(mmx)}"

    def draw_mm_cmd(self, mmy: float, mmx: float) -> str:
        """Dy,x"""
        return f"D{_mm_2_SU(mmy)},{_mm_2_SU(mmx)}"

    def upper_left_mm_cmd(self, mmy: float, mmx: float) -> str:
        r"""\y,x"""
        return f"\\{_mm_2_SU(mmy)},{_mm_2_SU(mmx)}"

    def lower_right_mm_cmd(self, mmy: float, mmx: float) -> str:
        """Zy,x"""
        return f"Z{_mm_2_SU(mmy)},{_mm_2_SU(mmx)}"

    def automatic_regmark_test_mm_cmd(
        self, height: float, width: float, top: float, left: float
    ) -> str:
        """TB123,h,w,t,l"""
        return f"TB123,{_mm_2_SU(height)},{_mm_2_SU(width)},{_mm_2_SU(top)},{_mm_2_SU(left)}"

    # Cameo 5 Alpha
    def automatic_quad_regmark_test_mm_cmd(
        self, height: float, width: float, top: float, left: float
    ) -> str:
        """TB124,h,w,t,l"""
        return f"TB124,{_mm_2_SU(height)},{_mm_2_SU(width)},{_mm_2_SU(top)},{_mm_2_SU(left)}"

    def manual_regmark_mm_cmd(self, height: float, width: float) -> str:
        """TB23,h,w"""
        return f"TB23,{_mm_2_SU(height)},{_mm_2_SU(width)}"

    def clip_point(self, x, y, bbox):
        """
        Clips coords x and y by the 'clip' element of bbox.
        Returns the clipped x, clipped y, and a flag which is true if
        no actual clipping took place.
        """
        inside = True
        if "clip" not in bbox:
            return x, y, inside
        if "count" not in bbox["clip"]:
            bbox["clip"]["count"] = 0
        if bbox["clip"]["llx"] - x > self.clip_fuzz:
            x = bbox["clip"]["llx"]
            inside = False
        if x - bbox["clip"]["urx"] > self.clip_fuzz:
            x = bbox["clip"]["urx"]
            inside = False
        if bbox["clip"]["ury"] - y > self.clip_fuzz:
            y = bbox["clip"]["ury"]
            inside = False
        if y - bbox["clip"]["lly"] > self.clip_fuzz:
            y = bbox["clip"]["lly"]
            inside = False
        if not inside:
            # print(f"Clipped point ({x},{y})", file=self.log)
            bbox["clip"]["count"] += 1
        return x, y, inside

    def plot_cmds(self, plist, bbox, x_off, y_off):
        """
        bbox coordinates are in mm
        bbox *should* contain a proper { 'clip': {'llx': , 'lly': , 'urx': , 'ury': } }
        otherwise a hardcoded flip width is used to make the coordinate system left aligned.
        x_off, y_off are in mm, relative to the clip urx, ury.
        """

        # Change by Alexander Senger:
        # Well, there seems to be a clash of different coordinate systems here:
        # Cameo uses a system with the origin in the top-left corner, x-axis
        # running from top to bottom and y-axis from left to right.
        # Inkscape uses a system where the origin is also in the top-left corner
        # but x-axis is running from left to right and y-axis from top to
        # bottom.
        # The transform between these two systems used so far was to set Cameo in
        # landscape-mode ("FN0.TB50,1" in Cameo-speak) and flip the x-coordinates
        # around the mean x-value (rotate by 90 degrees, mirror and shift x).
        # My proposed change: just swap x and y in the data (mirror about main diagonal)
        # This is easier and avoids utilizing landscape-mode.
        # Why should we bother? Pure technical reason: At the beginning of each cutting run,
        # Cameo makes a small "tick" in the margin of the media to align the blade.
        # This gives a small offset which is automatically compensated for in
        # portrait mode but not (correctly) in landscape mode.
        # As a result we get varying offsets which can be really annoying if doing precision
        # work.

        # Change by Sven Fabricius:
        # Update the code to use millimeters in all places to prevent mixing with device units.
        # The conversion to SU (SilhouetteUnits) will be done in command create function.
        # Removing all kinds of multiplying, dividing and rounding.

        if bbox is None:
            bbox = {}
        bbox["count"] = 0
        if not "only" in bbox:
            bbox["only"] = False
        if "clip" in bbox and "urx" in bbox["clip"]:
            flipwidth = bbox["clip"]["urx"]
        if "clip" in bbox and "llx" in bbox["clip"]:
            x_off += bbox["clip"]["llx"]
        if "clip" in bbox and "ury" in bbox["clip"]:
            y_off += bbox["clip"]["ury"]

        last_inside = True
        plotcmds = []
        for path in plist:
            if len(path) < 2:
                continue
            x = path[0][0] + x_off
            y = path[0][1] + y_off
            _bbox_extend(bbox, x, y)
            bbox["count"] += 1

            x, y, last_inside = self.clip_point(x, y, bbox)

            if bbox["only"] is False:
                plotcmds.append(self.move_mm_cmd(y, x))

            for j in range(1, len(path)):
                x = path[j][0] + x_off
                y = path[j][1] + y_off
                _bbox_extend(bbox, x, y)
                bbox["count"] += 1

                x, y, inside = self.clip_point(x, y, bbox)

                if bbox["only"] is False:
                    if not self.enable_sw_clipping or (inside and last_inside):
                        plotcmds.append(self.draw_mm_cmd(y, x))
                    else:
                        # // if outside the range just move
                        plotcmds.append(self.move_mm_cmd(y, x))
                last_inside = inside
        return plotcmds

    def plot(
        self,
        mediawidth=210.0,
        mediaheight=297.0,
        margintop=None,
        marginleft=None,
        pathlist=None,
        offset=None,
        bboxonly=False,
        end_paper_offset=0,
        endposition="below",
        regmark=False,
        regsearch=False,
        regwidth=180,
        reglength=230,
        regoriginx=15.0,
        regoriginy=20.0,
        quadregmarks=False,
        skip_init=False,
        skip_reset=False,
    ):
        """plot sends the pathlist to the device (real or dummy) and computes the
        bounding box of the pathlist, which is returned.

        Each path in pathlist is rendered as a connected stroke (aka "pen_down"
        mode). Movements between paths are not rendered (aka "pen_up" mode).

        A path is a sequence of 2-tupel, all measured in mm.
            The tool is lowered at the beginning and raised at the end of each path.
        offset = (X_MM, Y_MM) can be specified, to easily move the design to the
            desired position.  The top and left media margin is always added to the
            origin. Default: margin only.
        bboxonly:  True for drawing the bounding instead of the actual cut design;
                   None for not moving at all (just return the bounding box).
                   Default: False for normal cutting or drawing.
        end_paper_offset: [mm] adds to the final move, if endposition is 'below'.
                 If the end_paper_offset is negative, the end position is within the drawing
                 (reverse movements are clipped at the home position)
                 It reverse over the last home position.
        endposition: Default 'below': The media is moved to a position below the actual cut (so another
                 can be started without additional steps, also good for using the cross-cutter).
                 'start': The media is returned to the position where the cut started.
        Example: The letter Y (20mm tall, 9mm wide) can be generated with
                 pathlist=[[(0,0),(4.5,10),(4.5,20)],[(9,0),(4.5,10)]]
        """
        bbox = {}
        if margintop is None and "margin_top_mm" in self.hardware:
            margintop = self.hardware["margin_top_mm"]
        if marginleft is None and "margin_left_mm" in self.hardware:
            marginleft = self.hardware["margin_left_mm"]
        if margintop is None:
            margintop = 0
        if marginleft is None:
            marginleft = 0

        # if 'margin_top_mm' in s.hardware:
        #   print("hardware margin_top_mm = %s" % (s.hardware['margin_top_mm']), file=s.log)
        # if 'margin_left_mm' in s.hardware:
        #   print("hardware margin_left_mm = %s" % (s.hardware['margin_left_mm']), file=s.log)

        if self.leftaligned and "width_mm" in self.hardware:
            # marginleft += s.hardware['width_mm'] - mediawidth  ## FIXME: does not work.
            mediawidth = self.hardware["width_mm"]

        print(
            f"mediabox: ({marginleft:g},{margintop:g})-({mediawidth:g},{mediaheight:g})",
            file=self.log,
        )

        width = mediawidth
        height = mediaheight
        top = margintop
        left = marginleft
        if width < left:
            width = left
        if height < top:
            height = top

        x_off = left
        y_off = top
        if offset is None:
            offset = (0, 0)
        else:
            if type(offset) != type([]) and type(offset) != type(()):
                offset = (offset, 0)

        if (
            not "quadregmarks" in self.hardware
            or self.hardware["quadregmarks"] == False
        ):
            quadregmarks = False

        if regmark:
            # after registration logically (0,0) is at regmark position
            # compensate the offset of the regmark to the svg document origin.
            # bb = s.find_bbox(pathlist)
            # print("bb llx=%g ury=%g" % (bb['llx'], bb['ury']), file=s.log)
            # regoriginx = bb['llx']
            # regoriginy = bb['ury']
            print(
                f"bb regoriginx={regoriginx:g} regoriginy={regoriginy:g}", file=self.log
            )
            offset = (offset[0] - regoriginx, offset[1] - regoriginy)

            # Limit the cutting area inside cutting marks
            height = reglength
            width = regwidth

        if regmark and not skip_init:
            self.send_command(
                "TB50,0"
            )  # only with registration (it was TB50,1), landscape mode
            self.send_command("TB99")
            self.send_command(
                "TB52,2"
            )  # type of regmarks: 0='Original,SD', 2='Cameo,Portrait'
            self.send_command("TB51,400")  # length of regmarks
            self.send_command("TB53,10")  # width of regmarks
            self.send_command("TB55,1")

            if regsearch:
                # automatic regmark test
                # add a search range of 10mm
                if quadregmarks:
                    self.send_command(
                        self.automatic_quad_regmark_test_mm_cmd(
                            reglength,
                            regwidth,
                            max(regoriginy - 10, 0),
                            max(regoriginx - 10, 0),
                        )
                    )
                else:
                    self.send_command(
                        self.automatic_regmark_test_mm_cmd(
                            reglength,
                            regwidth,
                            max(regoriginy - 10, 0),
                            max(regoriginx - 10, 0),
                        )
                    )
            else:
                # manual regmark
                self.send_command(self.manual_regmark_mm_cmd(reglength, regwidth))

            # while True:
            #  s.write("\1b\05") #request status
            #  resp = s.read(timeout=1000)
            #  if resp != "    1\x03":
            #    break;

            resp = self.read(timeout=40000)  ## Allow 20s for reply...
            if resp != b"    0\x03":
                raise ValueError(f"Couldn't find registration marks. {str(resp)!s}")

            ## Looks like if the reg marks work it gets 3 messages back (if it fails it times out because it only gets the first message)
            # resp = s.read(timeout=40000) ## Allow 20s for reply...
            # if resp != "    0\x03":
            # raise ValueError("Couldn't find registration marks. (2)(%s)" % str(resp))

            # resp = s.read(timeout=40000) ## Allow 20s for reply...
            # if resp != "    1\x03":
            # raise ValueError("Couldn't find registration marks. (3)")

        # // I think this is the feed command. Sometimes it is 5588 - maybe a maximum?
        # s.write(b"FO%d\x03" % (height-top))

        # FMx, x = 0/1: 1 leads to additional horizontal offset of 5 mm, why? Has other profound
        # impact (will not cut in certain configuration if x=0). Seems dangerous. Not used
        # in communication of Sil Studio with Cameo2.
        # FEx,0 , x = 0 cutting of distinct paths in one go, x = 1 head is lifted at sharp angles
        # \xmin, ymin Zxmax,ymax, designate cutting area

        # needed only for the trackenhancing feature, defines the usable length, rollers three times forward and back.
        # needs a pressure of 19 or more, else nothing will happen
        # p = b"FU%d\x03" % (height)
        # p = b"FU%d,%d\x03" % (height,width) # optional
        # s.write(p)

        if (
            not has_capability(self.product_id(), "cameo3_on")
            and not skip_init
        ):
            self.send_command(
                [
                    self.upper_left_mm_cmd(0, 0),
                    self.lower_right_mm_cmd(height, width),
                    "L0",
                    "FE0,0",
                    "FF0,0,0",
                ]
            )

        bbox["clip"] = {"urx": width, "ury": top, "llx": left, "lly": height}
        bbox["only"] = bboxonly
        cmd_list = self.plot_cmds(pathlist, bbox, offset[0], offset[1])
        print("Final bounding box and point counts: " + str(bbox), file=self.log)

        if bboxonly == True:
            # move the bounding box
            cmd_list = [
                self.move_mm_cmd(bbox["ury"], bbox["llx"]),
                self.draw_mm_cmd(bbox["ury"], bbox["urx"]),
                self.draw_mm_cmd(bbox["lly"], bbox["urx"]),
                self.draw_mm_cmd(bbox["lly"], bbox["llx"]),
                self.draw_mm_cmd(bbox["ury"], bbox["llx"]),
            ]

        # potentially long command string needs extra care
        self._cancel_lift = None
        try:
            self.safe_send_command(cmd_list)
        except JobCancelled:
            # Lift the tool (unless the device paused it already) and park the
            # head like at the end of a normal job.
            if self._cancel_lift:
                self.send_command(self._cancel_lift)
            if not skip_reset:
                self.send_command(
                    self._end_position_cmds(bbox, endposition, end_paper_offset)
                )
            raise

        new_home = self._end_position_cmds(bbox, endposition, end_paper_offset)
        # new_home += b"FN0\x03TB50,0\x03"
        if not skip_reset:
            self.send_command(new_home)

        return {"bbox": bbox, "unit": 1, "trailer": new_home}

    def _end_position_cmds(self, bbox, endposition, end_paper_offset):
        # Silhouette Cameo2 does not start new job if not properly parked on left side
        # Attention: This needs the media to not extend beyond the left stop
        if not "llx" in bbox:
            bbox["llx"] = 0  # survive empty pathlist
        if not "lly" in bbox:
            bbox["lly"] = 0
        if not "urx" in bbox:
            bbox["urx"] = 0
        if not "ury" in bbox:
            bbox["ury"] = 0
        if endposition == "start":
            if has_capability(self.product_id(), "cameo3_on"):
                new_home = [
                    "L0",
                    self.upper_left_mm_cmd(0, 0),
                    self.move_mm_cmd(0, 0),
                    "J0",
                    "FN0",
                    "TB50,0",
                ]
            else:
                new_home = "H"
        else:  # includes 'below'
            new_home = [self.move_mm_cmd(bbox["lly"] + end_paper_offset, 0), "SO0"]
        return new_home

    def move_origin(self, feed_mm):
        self.wait_for_ready()
        self.send_command([self.move_mm_cmd(feed_mm, 0), "SO0", "FN0"])
        self.wait_for_ready()

    def load_dumpfile(self, file):
        """s is unused"""
        data1234 = None
        for line in open(file, "r"):
            if re.match(r"\s*\[", line):
                exec("data1234=" + line)
                break
            elif re.match(r"\s*<\s*svg", line):
                print(line)
                print(
                    "Error: xml/svg file. Please load into inkscape. Use extensions -> export -> sendto silhouette, [x] dump to file"
                )
                return None
            else:
                print(line, end="")
        return data1234
