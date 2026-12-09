import contextlib
import io
import inspect
import unittest
from unittest import mock

from silhouette import DeviceFactory as factory
from silhouette import Graphtec


class ConnectionFactoryTest(unittest.TestCase):
    def setUp(self):
        self.log = io.StringIO()
        self.device = mock.Mock(bus=1, address=2, idVendor=0x0b4d, idProduct=0x9999)
        self.device.is_kernel_driver_active.return_value = False
        self.usb = mock.Mock()
        self.usb.core.NoBackendError = factory.usb.core.NoBackendError
        self.usb.core.USBError = factory.usb.core.USBError
        self.rfcomm = mock.Mock()
        self.ble = mock.Mock()
        for name, value in (('usb', self.usb), ('BluetoothTransport', self.rfcomm),
                            ('BLETransport', self.ble)):
            patcher = mock.patch.object(factory, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def make_factory(self, **kwargs):
        dry_run = kwargs.pop('dry_run', False)
        for name, value in kwargs.items():
            name = {'devices': 'DEVICE_TABLE', 'platform': 'sys_platform',
                    'usb_transport': 'USBTransport', 'usb_context': 'usb1ctx',
                    'reset_needed': 'usb_reset_needed'}[name]
            patcher = mock.patch.object(factory, name, value, create=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        return factory.DeviceConnectionFactory(self.log, dry_run=dry_run)

    def test_no_discovery_callback_api(self):
        with self.subTest(api='hardware_changed'):
            self.assertNotIn('hardware_changed', inspect.signature(factory.DeviceConnectionFactory).parameters)
        with self.subTest(api='usb_probe'):
            self.assertNotIn('usb_probe', inspect.signature(factory.DeviceConnectionFactory.connect).parameters)
        with self.subTest(api='_find_usb_device'):
            self.assertFalse(hasattr(Graphtec.SilhouetteCameo, '_find_usb_device'))

    def test_connect_uses_own_usb_discovery(self):
        connection = self.make_factory()
        hardware = factory.DeviceDefinition(name='test')
        connection.hardware = hardware
        wrapper = mock.Mock()
        with mock.patch.object(connection, 'find_usb_device', return_value=self.device) as find, \
             mock.patch.object(factory, 'USBTransport', wrapper):
            result = connection.connect()
        find.assert_called_once_with()
        self.assertIs(result.hardware, hardware)
        self.assertIs(result.dev, self.device)
        self.assertIs(result.transport, wrapper.return_value)

    def test_selection_precedence_and_ble_filter(self):
        f = self.make_factory()
        for opts in ({'bluetooth_le': True}, {'bluetooth_name': ''},
                     {'bluetooth_identifier': ''}):
            with self.subTest(opts=opts):
                result = f.connect(bluetooth_addr='address', **opts)
                self.assertIs(result.transport, self.ble.connect.return_value)
                self.assertEqual(result.firmware_label, 'Bluetooth LE')
                self.rfcomm.connect.assert_not_called()
        name_filter = self.ble.connect.call_args.kwargs['name_filter']
        self.assertTrue(name_filter('CAMEO 5'))
        self.assertFalse(name_filter('unrelated'))
        result = f.connect(bluetooth_addr='address', bluetooth_channel=3)
        self.assertIs(result.transport, self.rfcomm.connect.return_value)
        self.assertEqual(result.firmware_label, 'Bluetooth')
        self.rfcomm.connect.assert_called_once_with('address', 3)

    def test_usb_known_order_and_linux_initialization(self):
        first, second = factory.DEVICE_TABLE[:2]
        self.usb.core.find.side_effect = [None, self.device]
        self.device.is_kernel_driver_active.return_value = True
        wrapper = mock.Mock()
        result = self.make_factory(devices=[first, second], platform='linux',
                                   usb_transport=wrapper).connect()
        self.assertEqual(self.usb.core.find.call_args_list, [
            mock.call(idVendor=first.vendor_id, idProduct=first.product_id),
            mock.call(idVendor=second.vendor_id, idProduct=second.product_id)])
        self.assertEqual(result.hardware, second)
        self.assertIsNone(result.firmware_label)
        self.assertIs(result.dev, self.device)
        wrapper.assert_called_once_with(self.device, need_interface=False)
        self.device.detach_kernel_driver.assert_called_once_with(0)
        self.device.set_configuration.assert_called_once_with()
        self.device.set_interface_altsetting.assert_called_once_with()

    def test_known_usb_connections_preserve_hardware_definition(self):
        definition = factory.DEVICE_TABLE[0]
        self.usb.core.find.return_value = self.device
        connection = self.make_factory(devices=[definition], platform='linux')
        first = connection.connect().hardware
        second = connection.connect().hardware
        self.assertEqual(first, definition)
        self.assertEqual(second, definition)
        self.assertEqual(connection.connect().hardware, definition)

    def test_unknown_and_missing_usb(self):
        self.usb.core.find.side_effect = [None, self.device]
        result = self.make_factory(devices=factory.DEVICE_TABLE[:1], platform='win32').connect()
        self.assertEqual(result.hardware, factory.DeviceDefinition(
            vendor_id=0x0b4d, product_id=0x9999, name='Unknown Graphtec device 0x9999'))
        self.device.set_configuration.assert_not_called()
        self.usb.core.find.side_effect = None
        self.usb.core.find.return_value = None
        result = self.make_factory(devices=[], dry_run=True, platform='linux').connect()
        self.assertEqual(result.hardware, factory.DeviceDefinition(name='Crashtest Dummy Device'))
        self.assertIsNone(result.transport)
        self.usb.core.find.side_effect = lambda **kw: [self.device] if kw.get('find_all') else None
        with self.assertRaisesRegex(ValueError, r'Devices: \(0b4d,9999\)'):
            self.make_factory(devices=[], platform='linux').connect()

    def test_no_backend_dry_run(self):
        self.usb.core.find.side_effect = factory.usb.core.NoBackendError('missing')
        result = self.make_factory(devices=factory.DEVICE_TABLE[:1], dry_run=True,
                                   platform='linux').connect()
        self.assertEqual(result.hardware, factory.DeviceDefinition(name='Crashtest Dummy Device'))
        self.assertEqual(self.usb.core.find.call_count, 2)

    def test_no_backend_listing_error_is_not_hidden(self):
        self.usb.core.find.side_effect = factory.usb.core.NoBackendError('missing')
        with self.assertRaises(factory.usb.core.NoBackendError):
            self.make_factory(devices=factory.DEVICE_TABLE[:1], platform='linux').connect()
        self.assertEqual(self.usb.core.find.call_count, 3)

    def test_configuration_usb_error_is_ignored(self):
        self.usb.core.find.return_value = self.device
        self.device.set_configuration.side_effect = factory.usb.core.USBError('configuration')
        result = self.make_factory(devices=factory.DEVICE_TABLE[:1], platform='linux').connect()
        self.assertIs(result.dev, self.device)
        self.device.set_interface_altsetting.assert_not_called()

    def test_macos_claim_and_failures_close_handle(self):
        context = mock.Mock()
        context.openByVendorIDAndProductID.return_value = self.device
        wrapper = mock.Mock()
        f = self.make_factory(devices=factory.DEVICE_TABLE[:1], platform='darwin',
                              usb_context=context, usb_transport=wrapper)
        result = f.connect()
        self.assertIs(result.dev, self.device)
        self.device.claimInterface.assert_called_once_with(0)
        self.device.close.assert_not_called()
        self.device.claimInterface.side_effect = RuntimeError('claim')
        with self.assertRaisesRegex(RuntimeError, 'claim'):
            f.connect()
        self.device.close.assert_called_once_with()
        self.device.close.reset_mock()
        self.device.claimInterface.side_effect = None
        wrapper.side_effect = RuntimeError('wrap')
        with self.assertRaisesRegex(RuntimeError, 'wrap'):
            f.connect()
        self.device.close.assert_called_once_with()

    def test_linux_permission_and_reset(self):
        self.usb.core.find.return_value = self.device
        self.device.is_kernel_driver_active.side_effect = factory.usb.core.USBError('denied', errno=13)
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit):
            self.make_factory(devices=factory.DEVICE_TABLE[:1], platform='linux').connect()
        self.assertIn('usb.core.USBError:', self.log.getvalue())
        self.assertIn('udev issue', stderr.getvalue())
        self.device.is_kernel_driver_active.side_effect = None
        self.device.reset.side_effect = [factory.usb.core.USBError('reset'), None]
        with mock.patch.object(factory.time, 'sleep') as sleep:
            self.make_factory(devices=factory.DEVICE_TABLE[:1], platform='linux', reset_needed=True).connect()
        self.assertEqual(self.device.reset.call_count, 2)
        sleep.assert_called_once_with(5)

    def test_bluetooth_errors_and_dummy(self):
        for opts, cls, label in [({'bluetooth_addr': 'addr'}, self.rfcomm, 'Bluetooth'),
                                 ({'bluetooth_le': True, 'bluetooth_identifier': 'id'}, self.ble, 'Bluetooth LE')]:
            with self.subTest(label=label):
                cls.connect.side_effect = OSError('failure')
                with self.assertRaisesRegex(ValueError, 'Could not open ' + label + ' connection'):
                    self.make_factory().connect(**opts)
                result = self.make_factory(dry_run=True).connect(**opts)
                self.assertIsNone(result.transport)
                self.assertEqual(result.hardware, factory.DeviceDefinition(name='Crashtest Dummy Device'))
                self.assertIn('continuing dry run', self.log.getvalue())


class ConsumerConnectionTest(unittest.TestCase):
    def test_constructor_delegates_selection_to_factory(self):
        connection = mock.Mock()
        transport = mock.Mock(location='fake')
        connection.connect.return_value = factory.ConnectionResult(
            transport, None, None, 'Bluetooth LE')
        hardware = factory.DeviceDefinition(name='Silhouette_Cameo5')
        connection.identify_bluetooth.return_value = hardware
        log = io.StringIO()
        with mock.patch.object(Graphtec, 'DeviceConnectionFactory', return_value=connection) as factory_class, \
             mock.patch.object(Graphtec.SilhouetteCameo, 'get_version', return_value='CAMEO 5') as version:
            cutter = Graphtec.SilhouetteCameo(log=log, bluetooth_le=True,
                                               bluetooth_name='name', bluetooth_identifier='id',
                                               bluetooth_addr='address', bluetooth_channel=3)
        factory_class.assert_called_once_with(log, False)
        connection.connect.assert_called_once_with(True, 'name', 'id', 'address', 3)
        version.assert_called_once_with()
        connection.identify_bluetooth.assert_called_once_with('CAMEO 5', 'Bluetooth LE', 'fake')
        self.assertIs(cutter.transport, transport)
        self.assertIs(cutter.hardware, hardware)
        cutter.__del__()
        cutter.transport = None

    def test_usb_constructor_uses_factory_discovery(self):
        definition = factory.DEVICE_TABLE[0]
        device = mock.Mock(bus=1, address=2)
        device.is_kernel_driver_active.return_value = False
        transport = mock.Mock()
        with mock.patch.object(factory, 'DEVICE_TABLE', [definition]), \
             mock.patch.object(factory, 'sys_platform', 'linux'), \
             mock.patch.object(factory.usb.core, 'find', return_value=device) as find, \
             mock.patch.object(factory, 'USBTransport', return_value=transport):
            cutter = Graphtec.SilhouetteCameo(log=io.StringIO())
        find.assert_called_once_with(idVendor=definition.vendor_id, idProduct=definition.product_id)
        self.assertEqual(cutter.hardware, definition)
        self.assertIs(cutter.dev, device)
        self.assertIs(cutter.transport, transport)
        cutter.__del__()
        cutter.transport = None

    def test_dry_run_without_device_and_force_override(self):
        with mock.patch.object(factory.usb.core, 'find', return_value=None):
            cutter = Graphtec.SilhouetteCameo(log=io.StringIO(), dry_run=True)
            self.assertEqual(cutter.hardware, factory.DeviceDefinition(name='Crashtest Dummy Device'))
            self.assertIsNone(cutter.transport)
            self.assertTrue(cutter.leftaligned)
            forced = Graphtec.SilhouetteCameo(log=io.StringIO(), dry_run=True,
                                             force_hardware='Silhouette_Cameo5')
            self.assertEqual(forced.hardware.name, 'Silhouette_Cameo5')

    def test_factory_retains_hardware_on_platform_initialization_failure(self):
        definition = factory.DeviceDefinition(vendor_id=1, product_id=2, name='test')
        device = mock.Mock(bus=1, address=2)
        context = mock.Mock()
        context.openByVendorIDAndProductID.return_value = device
        device.is_kernel_driver_active.side_effect = RuntimeError('init')
        device.claimInterface.side_effect = RuntimeError('init')
        for platform in ('linux', 'darwin'):
            with self.subTest(platform=platform), \
                 mock.patch.object(factory, 'DEVICE_TABLE', [definition]), \
                 mock.patch.object(factory, 'sys_platform', platform), \
                 mock.patch.object(factory, 'usb1ctx', context, create=True), \
                 mock.patch.object(factory.usb.core, 'find', return_value=device):
                connection = factory.DeviceConnectionFactory(io.StringIO())
                with self.assertRaisesRegex(RuntimeError, 'init'):
                    connection.connect()
                self.assertEqual(connection.hardware, definition)

    def test_macos_constructor_failure_closes_raw_handle_after_wrap(self):
        device = mock.Mock(bus=1, address=2)
        hardware = factory.DeviceDefinition(name='test', width_mm=300)
        transport = mock.Mock()
        result = factory.ConnectionResult(transport, hardware, device)

        class FailingCutter(Graphtec.SilhouetteCameo):
            def __setattr__(self, name, value):
                if name == 'dev':
                    raise RuntimeError('device assignment')
                super().__setattr__(name, value)

        with mock.patch.object(Graphtec, 'sys_platform', 'darwin'), \
             mock.patch.object(factory.DeviceConnectionFactory, 'connect', return_value=result):
            with self.assertRaisesRegex(RuntimeError, 'device assignment'):
                FailingCutter(log=io.StringIO())
        transport.close.assert_called_once_with()
        device.close.assert_called_once_with()

    def test_macos_constructor_interrupt_closes_handle_even_if_transport_close_fails(self):
        device = mock.Mock(bus=1, address=2)
        transport = mock.Mock()
        transport.close.side_effect = RuntimeError('close')
        hardware = factory.DeviceDefinition(name='test')
        definition = factory.DeviceDefinition(vendor_id=1, product_id=2, name='test')
        result = factory.ConnectionResult(transport, hardware, device)
        log = io.StringIO()
        with mock.patch.object(Graphtec, 'sys_platform', 'darwin'), \
             mock.patch.object(factory.DeviceConnectionFactory, 'connect', return_value=result), \
             mock.patch.object(factory, 'DEVICE_TABLE', [definition]), \
             mock.patch('builtins.print', side_effect=KeyboardInterrupt) as print_mock:
            with self.assertRaises(KeyboardInterrupt):
                Graphtec.SilhouetteCameo(log=log, force_hardware='test')
        print_mock.assert_called_once_with('NOTE: Overriding device from test to test', file=log)
        transport.close.assert_called_once_with()
        device.close.assert_called_once_with()

    def test_firmware_query_precedes_force_override_and_records_queries(self):
        transport = mock.Mock(location='fake', timeout_exceptions=(OSError,))
        transport.read_bytes.side_effect = [b'', b'CAMEO 5 V1.0\x03']
        transport.write_bytes.side_effect = lambda data, timeout: len(data)
        transcript = io.BytesIO()
        log = io.StringIO()
        with mock.patch.object(factory.BluetoothTransport, 'connect', return_value=transport):
            cutter = Graphtec.SilhouetteCameo(log=log, cmdfile=transcript, inc_queries=True,
                                             bluetooth_addr='addr', force_hardware='Silhouette_Portrait2')
        self.assertEqual(transcript.getvalue(), b'FG\x03')
        self.assertEqual(cutter.hardware.name, 'Silhouette_Portrait2')
        self.assertIn('Overriding device from Silhouette_Cameo5', log.getvalue())
        cutter.__del__()
        cutter.transport = None
        cutter.commands = None
        transport.close.assert_called_once_with()
        self.assertTrue(transcript.closed)

    def test_failed_identification_closes_transport_and_preserves_transcript_ownership(self):
        transport = mock.Mock(location='fake')
        transcript = io.BytesIO()
        with mock.patch.object(factory.BluetoothTransport, 'connect', return_value=transport), \
             mock.patch.object(Graphtec.SilhouetteCameo, 'get_version', return_value='CAMEO 5'), \
             mock.patch.object(factory.DeviceConnectionFactory, 'identify_bluetooth', side_effect=RuntimeError('lookup')):
            with self.assertRaisesRegex(RuntimeError, 'lookup'):
                Graphtec.SilhouetteCameo(log=io.StringIO(), cmdfile=transcript, bluetooth_addr='addr')
        transport.close.assert_called_once_with()
        # The partially initialized consumer still owns the transcript.
        self.assertTrue(transcript.closed)

    def test_bluetooth_identification_preserves_logs_for_both_transports(self):
        cases = (
            (factory.BluetoothTransport, {'bluetooth_addr': 'addr'}, 'Bluetooth'),
            (factory.BLETransport, {'bluetooth_le': True}, 'Bluetooth LE'),
        )
        for transport_class, options, label in cases:
            for firmware in ('CAMEO 5 V1.0', ' mystery '):
                with self.subTest(label=label, firmware=firmware):
                    transport = mock.Mock(location='fake')
                    log = io.StringIO()
                    with mock.patch.object(transport_class, 'connect', return_value=transport), \
                         mock.patch.object(Graphtec.SilhouetteCameo, 'get_version', return_value=firmware):
                        cutter = Graphtec.SilhouetteCameo(log=log, **options)
                    if firmware.startswith('CAMEO'):
                        self.assertEqual(cutter.hardware.name, 'Silhouette_Cameo5')
                        self.assertIn("Silhouette_Cameo5 (firmware 'CAMEO 5 V1.0') connected on fake", log.getvalue())
                    else:
                        self.assertEqual(cutter.hardware, factory.DeviceDefinition(
                            name=f'Unknown {label} Graphtec device (mystery)'))
                        self.assertIn(f"Connected to unrecognized {label} device (firmware ' mystery ') on fake;", log.getvalue())
                    cutter.__del__()
                    cutter.transport = None

    def test_failed_query_remains_unknown_and_connection_stays_open(self):
        transport = mock.Mock(location='fake')
        log = io.StringIO()
        with mock.patch.object(factory.BLETransport, 'connect', return_value=transport), \
             mock.patch.object(Graphtec.SilhouetteCameo, 'get_version', side_effect=OSError('query')):
            cutter = Graphtec.SilhouetteCameo(log=log, bluetooth_le=True)
        self.assertEqual(cutter.hardware, factory.DeviceDefinition(name='Unknown Bluetooth LE Graphtec device'))
        self.assertIn('Bluetooth LE firmware version query failed: query', log.getvalue())
        transport.close.assert_not_called()
        cutter.__del__()
        cutter.transport = None
        transport.close.assert_called_once_with()

    def test_ble_discovery_name_does_not_identify_model(self):
        transport = mock.Mock(location='fake')
        with mock.patch.object(factory.BLETransport, 'connect', return_value=transport), \
             mock.patch.object(Graphtec.SilhouetteCameo, 'get_version', return_value='unknown'):
            cutter = Graphtec.SilhouetteCameo(log=io.StringIO(), bluetooth_name='CAMEO 5')
        self.assertEqual(cutter.hardware, factory.DeviceDefinition(name='Unknown Bluetooth LE Graphtec device (unknown)'))
        cutter.__del__()
        cutter.transport = None


if __name__ == '__main__':
    unittest.main()
