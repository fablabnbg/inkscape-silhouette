"""Tests for device definitions, capability lookup and model identification."""

import io
import unittest
from unittest import mock

from silhouette import DeviceFactory as factory
from silhouette import Graphtec


class DeviceFactoryTest(unittest.TestCase):
    def test_device_table_is_the_hardware_source(self):
        self.assertFalse(hasattr(factory, 'DEVICE'))
        for entry in factory.DEVICE_TABLE:
            with self.subTest(device=entry.name):
                self.assertIsInstance(entry, factory.DeviceDefinition)
                self.assertEqual(factory._hardware_by_product_id(entry.product_id), entry)

    def test_named_fields_preserve_optional_hardware_values(self):
        entry = factory.DeviceDefinition(vendor_id=1, product_id=2, name='test',
                                         margin_left_mm=0.0, regmark=False, cameo4=True)
        self.assertEqual(entry.margin_left_mm, 0.0)
        self.assertFalse(entry.regmark)
        self.assertTrue(entry.cameo4)
        self.assertIsNone(entry.width_mm)
        legacy = next(device for device in factory.DEVICE_TABLE if device.name == 'Silhouette_SD_1')
        for field in ('width_mm', 'length_mm', 'margin_left_mm', 'margin_top_mm',
                      'regmark', 'quadregmarks', 'max_pressure'):
            with self.subTest(field=field):
                self.assertIsNone(getattr(legacy, field))
        cameo2 = next(device for device in factory.DEVICE_TABLE if device.name == 'Silhouette_Cameo2')
        self.assertEqual(cameo2.margin_left_mm, 0.0)
        self.assertFalse(cameo2.cameo4)
        unknown = factory.DeviceDefinition(name='unknown')
        self.assertIsNone(unknown.vendor_id)
        self.assertIsNone(unknown.product_id)
        self.assertEqual(factory.DeviceDefinition().name, '')

    def test_product_lookup_returns_immutable_definition(self):
        entry = factory.DEVICE_TABLE[0]
        lookup = factory._hardware_by_product_id(entry.product_id)
        self.assertEqual(lookup, entry)
        with self.assertRaises(AttributeError):
            lookup.name = 'changed'
        self.assertEqual(factory._hardware_by_product_id(entry.product_id), entry)

    def test_product_lookup_returns_first_collision_regardless_of_vendor(self):
        first = factory.DeviceDefinition(vendor_id=1, product_id=7, name='first')
        second = factory.DeviceDefinition(vendor_id=2, product_id=7, name='second')
        for devices in ([first, second], [second, first]):
            with mock.patch.object(factory, 'DEVICE_TABLE', devices):
                self.assertEqual(factory._hardware_by_product_id(7), devices[0])
                self.assertIsNone(factory._hardware_by_product_id(8))

    def test_model_capability_fields(self):
        portrait3 = factory._hardware_by_product_id(factory.PRODUCT_ID_SILHOUETTE_PORTRAIT3)
        portrait4 = factory._hardware_by_product_id(factory.PRODUCT_ID_SILHOUETTE_PORTRAIT4)
        portrait2 = factory._hardware_by_product_id(factory.PRODUCT_ID_SILHOUETTE_PORTRAIT2)
        cameo3 = factory._hardware_by_product_id(factory.PRODUCT_ID_SILHOUETTE_CAMEO3)
        self.assertFalse(portrait3.two_tools)
        self.assertFalse(portrait4.two_tools)
        self.assertTrue(portrait2.autoblade_depth)
        self.assertTrue(cameo3.two_tools)

    def test_capabilities_follow_selected_hardware(self):
        cutter = Graphtec.SilhouetteCameo.__new__(Graphtec.SilhouetteCameo)
        cutter.hardware = factory._hardware_by_product_id(factory.PRODUCT_ID_SILHOUETTE_CAMEO4)
        cutter.commands = None
        self.assertTrue(cutter.supports_interrupts())
        with mock.patch.object(factory, 'DEVICE_TABLE', []):
            self.assertTrue(cutter.supports_interrupts())
        cutter.hardware = cutter.hardware._replace(cameo4=False)
        self.assertFalse(cutter.supports_interrupts())

    def test_bluetooth_priorities_are_global_and_unique(self):
        priorities = [priority for entry in factory.DEVICE_TABLE
                      for priority, pattern in entry.bluetooth_patterns]
        self.assertEqual(len(priorities), len(set(priorities)))
        for text, product in (
            ('portrait2 cameo 4 pro', factory.PRODUCT_ID_SILHOUETTE_CAMEO4PRO),
            ('cameo 5 plus cameo 5 alpha', factory.PRODUCT_ID_SILHOUETTE_CAMEO5ALPHA),
            ('cameo 5 cameo 5 alpha plus', factory.PRODUCT_ID_SILHOUETTE_CAMEO5ALPHA_PLUS),
        ):
            with self.subTest(text=text):
                self.assertEqual(factory._match_bluetooth_hardware(text),
                                 factory._hardware_by_product_id(product))
        self.assertIsNone(factory._match_bluetooth_hardware('unknown'))

    def test_each_bluetooth_model_resolves_to_the_usb_entry_on_both_transports(self):
        examples = (
            ('CAMEO 5 ALPHA PLUS', factory.PRODUCT_ID_SILHOUETTE_CAMEO5ALPHA_PLUS),
            ('CAMEO 5 ALPHA', factory.PRODUCT_ID_SILHOUETTE_CAMEO5ALPHA),
            ('CAMEO 5 PLUS', factory.PRODUCT_ID_SILHOUETTE_CAMEO5PLUS),
            ('CAMEO 5', factory.PRODUCT_ID_SILHOUETTE_CAMEO5),
            ('CAMEO PRO MARK2', factory.PRODUCT_ID_SILHOUETTE_CAMEO_PRO_MK_II),
            ('CAMEO 4 PLUS', factory.PRODUCT_ID_SILHOUETTE_CAMEO4PLUS),
            ('CAMEO 4 PRO', factory.PRODUCT_ID_SILHOUETTE_CAMEO4PRO),
            ('CAMEO4', factory.PRODUCT_ID_SILHOUETTE_CAMEO4),
            ('CAMEO3', factory.PRODUCT_ID_SILHOUETTE_CAMEO3),
            ('PORTRAIT4', factory.PRODUCT_ID_SILHOUETTE_PORTRAIT4),
            ('PORTRAIT3', factory.PRODUCT_ID_SILHOUETTE_PORTRAIT3),
            ('PORTRAIT2', factory.PRODUCT_ID_SILHOUETTE_PORTRAIT2),
        )
        for model, product in examples:
            expected = factory._hardware_by_product_id(product)
            for transport_class, options in (
                (factory.BluetoothTransport, {'bluetooth_addr': 'address', 'bluetooth_channel': 1}),
                (factory.BLETransport, {'bluetooth_le': True, 'bluetooth_identifier': 'identifier'}),
            ):
                with self.subTest(model=model, options=options):
                    transport = mock.Mock(location='fake')
                    with mock.patch.object(transport_class, 'connect', return_value=transport), \
                         mock.patch.object(Graphtec.SilhouetteCameo, 'get_version',
                                           return_value='  ' + model.lower() + ' V1.02  '):
                        cutter = Graphtec.SilhouetteCameo(log=io.StringIO(), **options)
                    self.assertEqual(cutter.hardware, expected)
                    cutter.__del__()
                    cutter.transport = None

    def test_unknown_usb_vendor_collision_does_not_inherit_capabilities(self):
        cutter = Graphtec.SilhouetteCameo.__new__(Graphtec.SilhouetteCameo)
        cutter.hardware = factory.DeviceDefinition(
            vendor_id=factory.VENDOR_ID_GRAPHTEC,
            product_id=factory.PRODUCT_ID_SILHOUETTE_CAMEO5ALPHA,
            name='Unknown Graphtec device')
        cutter.commands = None
        self.assertFalse(cutter.supports_interrupts())

    def test_factory_bluetooth_lookup_patch_points(self):
        entry = factory.DeviceDefinition(product_id=7, vendor_id=2, name='test')
        hardware = entry
        regex = mock.Mock()
        regex.search.return_value = True
        with mock.patch.object(factory, 're', regex), \
             mock.patch.object(factory, 'DEVICE_TABLE', [entry]), \
             mock.patch.object(factory, 'BLUETOOTH_NAME_TO_PRODUCT_ID', [('TEST', 7)]):
            self.assertEqual(factory._match_bluetooth_hardware(' example '), hardware)
        regex.search.assert_called_once_with('TEST', 'EXAMPLE')
        with mock.patch.object(factory, '_hardware_by_product_id', return_value=hardware) as lookup:
            self.assertEqual(factory._match_bluetooth_hardware('CAMEO 5'), hardware)
            lookup.assert_called_once_with(factory.PRODUCT_ID_SILHOUETTE_CAMEO5)


if __name__ == '__main__':
    unittest.main()
