"""Compatibility checks for the extracted protocol layer."""

import io
import subprocess
import sys
import unittest
from unittest import mock

from silhouette import Graphtec
from silhouette.DeviceFactory import ConnectionResult, DeviceDefinition
from silhouette.GraphtecProtocol import GraphtecProtocol
from test.test_protocol_baseline import FakeTransport, cutter_with


class ProtocolExtractionTest(unittest.TestCase):
    def test_protocol_import_does_not_load_factory_or_cutter(self):
        code = ("import sys; from silhouette.GraphtecProtocol import GraphtecProtocol; "
                "assert 'silhouette.DeviceFactory' not in sys.modules; "
                "assert 'silhouette.Graphtec' not in sys.modules")
        subprocess.run([sys.executable, '-c', code], check=True)

    def test_protocol_and_job_control_methods_are_inherited(self):
        for name in ('read', 'try_read', 'write', 'send_command',
                     'send_escape', 'send_receive_command', 'safe_write',
                     'safe_send_command', '_controlled_write',
                     '_wait_chunk_done', '_job_checkpoint'):
            with self.subTest(name=name):
                self.assertIs(getattr(Graphtec.SilhouetteCameo, name),
                              getattr(GraphtecProtocol, name))
                self.assertNotIn(name, Graphtec.SilhouetteCameo.__dict__)
        for name in ('status', 'supports_interrupts'):
            with self.subTest(name=name):
                self.assertIn(name, Graphtec.SilhouetteCameo.__dict__)
                self.assertIn(name, GraphtecProtocol.__dict__)
                self.assertIsNot(getattr(Graphtec.SilhouetteCameo, name),
                                 getattr(GraphtecProtocol, name))

    def test_parent_operates_with_selected_transport_without_cutter(self):
        transport = FakeTransport(reads=[OSError('poll'), b'firmware\x03'])
        transcript = io.BytesIO()
        protocol = GraphtecProtocol(log=io.StringIO(), cmdfile=transcript,
                                    inc_queries=True)
        protocol.transport = transport
        self.assertEqual(protocol.send_receive_command('FG', tx_timeout=123,
                                                       rx_timeout=456), 'firmware')
        self.assertEqual(transport.calls, [('read', 64, 10),
                         ('write', b'FG\x03', 123), ('read', 64, 456)])
        self.assertEqual(transcript.getvalue(), b'FG\x03')
        self.assertIs(protocol.transport, transport)

    def test_parent_mock_responses_can_be_customized_per_instance(self):
        protocol = GraphtecProtocol(log=io.StringIO())
        other = GraphtecProtocol(log=io.StringIO())
        protocol.mock_responses[b'Q\x03'] = b'custom\x03'
        protocol.mock_regmark_prefixes = (b'REG',)
        protocol.mock_regmark_response = b'found\x03'
        self.assertEqual(protocol.send_receive_command('Q'), 'custom')
        protocol.write(b'REG data')
        self.assertEqual(protocol.read(), b'found\x03')
        self.assertIsNone(protocol.read())
        self.assertIsNone(other.send_receive_command('Q'))
        other.write(b'REG data')
        self.assertIsNone(other.read())
        other.write(b'TB123,100,200\x03')
        self.assertEqual(other.read(), b'    0\x03')

    def test_derived_cutter_can_customize_instance_mock_responses(self):
        class Derived(Graphtec.SilhouetteCameo):
            def __init__(self):
                GraphtecProtocol.__init__(self, log=io.StringIO())
                self.mock_responses[b'Q\x03'] = b'derived\x03'
                self.mock_regmark_prefixes = (b'DERIVED',)
                self.mock_regmark_response = b'derived-reg\x03'

        cutter = Derived()
        self.assertEqual(cutter.send_receive_command('Q'), 'derived')
        cutter.write(b'DERIVED')
        self.assertEqual(cutter.read(), b'derived-reg\x03')
        cutter.write(b'TB123,')
        self.assertIsNone(cutter.read())

    def test_cutter_framing_patch_points_and_overrides_are_preserved(self):
        cutter = cutter_with(FakeTransport())
        with mock.patch.object(cutter, 'delimit_commands', return_value=b'framed') as frame, \
             mock.patch.object(cutter, 'to_bytes', side_effect=lambda data: data) as convert, \
             mock.patch('silhouette.GraphtecProtocol.CMD_ESC', b'escape'):
            cutter.send_command('Q')
            cutter.send_escape(b'!')
        frame.assert_called_once_with('Q')
        self.assertEqual(convert.call_args_list, [mock.call(b'framed'), mock.call(b'escape!')])
        self.assertEqual(cutter.transport.calls, [('read', 64, 10),
                         ('write', b'framed', 10000), ('read', 64, 10),
                         ('write', b'escape!', 10000)])

        class Derived(Graphtec.SilhouetteCameo):
            def write(self, data, is_query=False, timeout=10000):
                self.sent = (data, is_query, timeout)

        derived = Derived.__new__(Derived)
        derived.commands = None
        derived.transport = None
        derived.send_command('Q', is_query=True, timeout=42)
        self.assertEqual(derived.sent, (b'Q\x03', True, 42))

    def test_replacing_protocol_time_controls_retry_sleep(self):
        cutter = cutter_with(FakeTransport(writes=[0, 1]))
        clock = mock.Mock()
        with mock.patch('silhouette.GraphtecProtocol.time', clock):
            cutter.write(b'x')
        clock.sleep.assert_called_once_with(1)

    def test_bluetooth_query_has_initialized_protocol_state(self):
        transport = FakeTransport(reads=[OSError('poll'), b'CAMEO 5 V1.0\x03'])
        transport.location = 'fake'
        transport.close = mock.Mock()
        transcript = io.BytesIO()
        log = io.StringIO()
        hardware = DeviceDefinition(vendor_id=0, product_id=0, name='CAMEO 5', width_mm=300)
        with mock.patch.object(Graphtec, 'DeviceConnectionFactory') as factory_class:
            factory = factory_class.return_value
            factory.connect.return_value = ConnectionResult(transport, None, None, 'Bluetooth')
            factory.identify_bluetooth.return_value = hardware
            cutter = Graphtec.SilhouetteCameo(log=log, cmdfile=transcript,
                                             inc_queries=True, dry_run=True,
                                             bluetooth_addr='00:11:22:33:44:55')
        factory_class.assert_called_once_with(log, True)
        factory.connect.assert_called_once_with(False, None, None, '00:11:22:33:44:55', None)
        factory.identify_bluetooth.assert_called_once_with('CAMEO 5 V1.0', 'Bluetooth', 'fake')
        self.assertIs(cutter.hardware, hardware)
        self.assertEqual(transport.calls, [('read', 64, 10),
                         ('write', b'FG\x03', 10000), ('read', 64, 10000)])
        self.assertEqual(transcript.getvalue(), b'FG\x03')
        self.assertIsNone(cutter.mock_response)
        cutter.__del__()
        cutter.transport = None
        cutter.commands = None
        transport.close.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
