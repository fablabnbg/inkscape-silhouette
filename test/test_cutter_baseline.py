"""Representative cutter command streams, captured without physical hardware.

These characterize the current implementation, including its asymmetric Alpha
pressure clamp. They do not validate physical cutter behavior, all device/mat
combinations, registration failures, or job-control and transport edge cases.
"""

import io
import unittest
from unittest.mock import patch

from silhouette import DeviceFactory as factory
from silhouette import Graphtec
from silhouette.DeviceFactory import ConnectionResult
from silhouette.Transport import Transport


class FakeTransport(Transport):
    def __init__(self, tool_setup=b'2,2\x03'):
        self.tool_setup = tool_setup
        self.writes = []
        self.last_write = b''

    def write_bytes(self, data, timeout):
        self.writes.append(data)
        self.last_write = data
        return len(data)

    def read_bytes(self, size, timeout):
        if timeout == 10:
            raise OSError('no unsolicited data')
        if self.last_write == b'\x1b\x15':
            return self.tool_setup
        if self.last_write == b'\x1b\x05':
            return b'0\x03'
        if self.last_write.startswith((b'TB123,', b'TB124,', b'TB23,')):
            return b'    0\x03'
        return b'1.00\x03'


def make_cutter(name, tool_setup=b'2,2\x03', dummy=False):
    if name in ('Unknown Graphtec device', 'Crashtest Dummy Device'):
        hardware = factory.DeviceDefinition(name=name)
    else:
        hardware = next(device for device in factory.DEVICE_TABLE
                        if device.name == name)
    transport = None if dummy else FakeTransport(tool_setup)
    # Replace discovery only; initialize both cutter and protocol normally.
    with patch.object(Graphtec, 'DeviceConnectionFactory') as factory_class:
        factory_class.return_value.connect.return_value = ConnectionResult(
            transport=transport, hardware=hardware, dev=None)
        return Graphtec.SilhouetteCameo(log=io.StringIO(), cmdfile=io.BytesIO(),
                                       inc_queries=True, dry_run=dummy)


def stream(*commands):
    return b''.join(command + b'\x03' for command in commands)


class CutterBaselineTest(unittest.TestCase):
    def assert_stream(self, cutter, expected):
        self.assertEqual(cutter.commands.getvalue(), expected)
        if cutter.transport is not None:
            self.assertEqual(b''.join(cutter.transport.writes), expected)

    def test_full_setup_by_model(self):
        init = b'\x1b\x04' + stream(b'FG')
        modern_init = init + stream(b'TB71', b'FA')
        mat = stream(b'TG3', b'FN0', b'TB50,0', b'\\0,0', b'Z6096,4064')
        legacy = stream(b'FW132', b'!10', b'FX5', b'FC18', b'FY1',
                        b'FN0', b'TB50,0', b'FE0,0')
        modern = stream(b'FX5,1', b'TJ0', b'!10,1', b'FC0,1,1',
                        b'FE0,1', b'FF1,0,1', b'FF1,1,1', b'FX5,1',
                        b'TJ3', b'FC18,1,1')
        cases = {
            'Silhouette_Cameo3': modern_init + stream(b'TC') + mat +
                stream(b'J1', b'!10,1', b'FX5,1', b'FE0,1', b'FF1,0,1',
                       b'FF1,1,1', b'FC0,1,1', b'FC18,1,1'),
            'Silhouette_Portrait2': init + legacy,
            'Silhouette_Portrait3': modern_init + mat + b'\x1b\x15' + modern,
            'Silhouette_Portrait4': modern_init + mat + b'\x1b\x15' + modern,
            'Silhouette_Cameo5_Alpha': modern_init + mat + b'\x1b\x15' +
                stream(b'J1') + modern,
            'Craft_Robo_CC200-20': init + legacy,
            'Silhouette_SD_1': init + legacy,
            'Unknown Graphtec device': init + legacy,
            'Crashtest Dummy Device': init + legacy,
        }
        for name, expected in cases.items():
            with self.subTest(model=name):
                cutter = make_cutter(name, dummy=name == 'Crashtest Dummy Device')
                cutter.setup(cuttingmat='portrait_8x12')
                self.assert_stream(cutter, expected)

    def test_boundary_and_mat_selection(self):
        for mat, expected in [
            ('portrait_8_5x12', stream(b'TG11', b'FN0', b'TB50,0', b'\\0,0', b'Z6096,4318')),
            ('no_mat', stream(b'TG0', b'FN0', b'TB50,0', b'\\0,0', b'Z365800,4320')),
            ('invalid', stream(b'TG0', b'FN0', b'TB50,0', b'\\0,0', b'Z365800,4320')),
        ]:
            with self.subTest(mat=mat):
                cutter = make_cutter('Silhouette_Portrait4')
                cutter.set_boundary(1, 2, 3, 4)
                cutter.set_cutting_mat(mat, 100, 200)
                self.assert_stream(cutter, stream(b'\\1,2', b'Z3,4') + expected)
        cutter = make_cutter('Silhouette_Portrait2')
        cutter.set_cutting_mat('portrait_8x12', 100, 200)
        self.assert_stream(cutter, b'')

    def test_pressure_speed_and_toolholder_clamps(self):
        cases = [
            ('Silhouette_Cameo5_Alpha', 50, 50, 2,
             b'\x1b\x15' + stream(b'J2', b'FX40,2', b'TJ0', b'!30,2', b'FC0,1,2',
                                  b'FE0,2', b'FF1,0,2', b'FF1,1,2', b'FX33,2', b'TJ3', b'FC18,1,2')),
            ('Silhouette_Portrait3', 0, 0, 1,
             b'\x1b\x15' + stream(b'FX0,1', b'TJ0', b'!1,1', b'FC0,1,1',
                                  b'FE0,1', b'FF1,0,1', b'FF1,1,1', b'FX1,1', b'TJ3', b'FC18,1,1')),
            ('Silhouette_Cameo3', 50, 50, 2,
             stream(b'J2', b'!10,2', b'FX33,2', b'FE0,2', b'FF1,0,2', b'FF1,1,2', b'FC0,1,2', b'FC18,1,2')),
            ('Silhouette_Portrait2', 0, 0, 1, stream(b'!1', b'FX1', b'FC18')),
        ]
        for name, pressure, speed, holder, expected in cases:
            with self.subTest(model=name):
                cutter = make_cutter(name)
                cutter.setup(media=None, pressure=pressure, speed=speed,
                             toolholder=holder, skip_init=True)
                self.assert_stream(cutter, expected)

    def test_autoblade_depth_and_tool_selection(self):
        cases = [
            ('Silhouette_Portrait2', b'2,2\x03', 1, 15, stream(b'FC18', b'J1', b'TF10,1')),
            ('Silhouette_Cameo3', b'2,2\x03', 1, -1,
             stream(b'J1', b'FE0,1', b'FF1,0,1', b'FF1,1,1', b'FC0,1,1', b'FC18,1,1', b'TF0,1')),
            ('Silhouette_Cameo3', b'2,2\x03', 2, 5,
             stream(b'J2', b'FE0,2', b'FF1,0,2', b'FF1,1,2', b'FC0,1,2', b'FC18,1,2')),
            ('Silhouette_Portrait4', b'7,0\x03', 1, 5,
             b'\x1b\x15' + stream(b'FC0,1,1', b'FE0,1', b'FF1,0,1', b'FF1,1,1', b'FC18,1,1')),
            ('Silhouette_Portrait3', b'2,0\x03', 1, 5,
             b'\x1b\x15' + stream(b'FC0,1,1', b'FE0,1', b'FF1,0,1', b'FF1,1,1', b'FC18,1,1', b'TF5,1')),
            ('Silhouette_Cameo5_Alpha', b'0,0\x03', 1, 5,
             b'\x1b\x15' + stream(b'J1', b'FC0,1,1', b'FE0,1', b'FF1,0,1', b'FF1,1,1', b'FC18,1,1', b'TF5,1')),
            ('Craft_Robo_CC200-20', b'2,2\x03', 1, 5, stream(b'FC18')),
        ]
        for name, tool, holder, depth, expected in cases:
            with self.subTest(model=name, holder=holder):
                cutter = make_cutter(name, tool_setup=tool)
                cutter.setup(media=None, toolholder=holder, autoblade=True,
                             depth=depth, skip_init=True)
                self.assert_stream(cutter, expected)

    def test_registration_manual_automatic_and_quad(self):
        prefix = stream(b'TB50,0', b'TB99', b'TB52,2', b'TB51,400', b'TB53,10', b'TB55,1')
        legacy_boundary = stream(b'\\0,0', b'Z4600,3600', b'L0', b'FE0,0', b'FF0,0,0')
        cases = [
            ('Silhouette_Cameo3', False, True, b'TB23,4600,3600', b''),
            ('Silhouette_Portrait3', True, True, b'TB123,4600,3600,200,100', b''),
            ('Silhouette_Cameo5_Alpha', True, True, b'TB124,4600,3600,200,100', b''),
            ('Unknown Graphtec device', True, True, b'TB123,4600,3600,200,100', legacy_boundary),
            ('Crashtest Dummy Device', True, True, b'TB123,4600,3600,200,100', legacy_boundary),
        ]
        for name, search, quad, regcmd, boundary in cases:
            with self.subTest(model=name):
                cutter = make_cutter(name, dummy=name == 'Crashtest Dummy Device')
                cutter.plot(pathlist=[], regmark=True, regsearch=search,
                            quadregmarks=quad, skip_reset=True)
                self.assert_stream(cutter, prefix + stream(regcmd) + boundary)

    def test_plot_clipping_and_end_positions(self):
        path = [[(1, 2), (4, 5), (12, 5), (3, 3)], [(7, 8)]]
        for name, boundary, trailer in [
            ('Silhouette_Portrait4', b'', stream(b'L0', b'\\0,0', b'M0,0', b'J0', b'FN0', b'TB50,0')),
            ('Silhouette_SD_1', stream(b'\\0,0', b'Z200,200', b'L0', b'FE0,0', b'FF0,0,0'), stream(b'H')),
        ]:
            with self.subTest(model=name):
                cutter = make_cutter(name)
                cutter.leftaligned = False
                result = cutter.plot(mediawidth=10, mediaheight=10, pathlist=path,
                                     endposition='start')
                self.assertEqual(result['bbox']['count'], 4)
                self.assertEqual(result['bbox']['clip']['count'], 1)
                self.assert_stream(cutter, boundary + stream(b'M40,20', b'D100,80',
                    b'M100,200', b'M60,60') + b'\x1b\x05' + trailer)

    def test_pen_setup_and_bbox_only_plot(self):
        cutter = make_cutter('Silhouette_Portrait4')
        cutter.setup(media=None, pen=True, sharpencorners=True, skip_init=True)
        self.assert_stream(cutter, b'\x1b\x15' + stream(
            b'FC0,1,1', b'FE1,1', b'FF0,0,1', b'FF0,0,1', b'FC0,1,1'))

        cutter = make_cutter('Silhouette_Portrait4')
        result = cutter.plot(pathlist=[[(1, 2), (3, 4)]], bboxonly=True,
                             skip_init=True, skip_reset=True)
        self.assertEqual(result['trailer'], ['M80,0', 'SO0'])
        self.assert_stream(cutter, stream(b'M40,20', b'D40,60', b'D80,60',
                                          b'D80,20', b'D40,20') + b'\x1b\x05')

    def test_dummy_below_plot(self):
        cutter = make_cutter('Crashtest Dummy Device', dummy=True)
        result = cutter.plot(mediawidth=10, mediaheight=10,
                             pathlist=[[(1, 2), (3, 4)]], end_paper_offset=2)
        self.assertEqual(result['trailer'], ['M120,0', 'SO0'])
        self.assert_stream(cutter, stream(b'\\0,0', b'Z200,200', b'L0', b'FE0,0', b'FF0,0,0',
                                         b'M40,20', b'D80,60') + b'\x1b\x05' + stream(b'M120,0', b'SO0'))


if __name__ == '__main__':
    unittest.main()
