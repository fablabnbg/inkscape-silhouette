"""Tests for device definitions, capability lookup and model identification."""

import io
import unittest
from unittest import mock

from silhouette import DeviceFactory as factory
from silhouette import Graphtec


class DeviceFactoryTest(unittest.TestCase):
    def test_device_table_preserves_usb_order_and_identity(self):
        self.assertEqual([entry.hardware for entry in factory.DEVICE_TABLE], factory.DEVICE)
        for entry in factory.DEVICE_TABLE:
            hardware = entry.hardware
            self.assertIs(factory._hardware_by_product_id(hardware['product_id']), hardware)

    def test_product_lookup_returns_first_collision_regardless_of_vendor(self):
        first = {'vendor_id': 1, 'product_id': 7, 'name': 'first'}
        second = {'vendor_id': 2, 'product_id': 7, 'name': 'second'}
        for devices in ([first, second], [second, first]):
            with mock.patch.object(factory, 'DEVICE', devices):
                self.assertIs(factory._hardware_by_product_id(7), devices[0])
                self.assertIsNone(factory._hardware_by_product_id(8))

    def test_capabilities_follow_table_for_all_products(self):
        for capability in ('cameo4', 'cameo3_on', 'two_tools', 'autoblade_depth'):
            for entry in factory.DEVICE_TABLE:
                product = entry.hardware['product_id']
                with self.subTest(capability=capability, product=product):
                    self.assertEqual(factory.has_capability(product, capability),
                                     getattr(entry, capability))
            self.assertFalse(factory.has_capability(None, capability))
        self.assertFalse(factory.has_capability(factory.PRODUCT_ID_SILHOUETTE_PORTRAIT3, 'two_tools'))
        self.assertFalse(factory.has_capability(factory.PRODUCT_ID_SILHOUETTE_PORTRAIT4, 'two_tools'))
        self.assertTrue(factory.has_capability(factory.PRODUCT_ID_SILHOUETTE_PORTRAIT2, 'autoblade_depth'))
        self.assertTrue(factory.has_capability(factory.PRODUCT_ID_SILHOUETTE_CAMEO3, 'two_tools'))

    def test_capability_queries_follow_current_table(self):
        product = factory.PRODUCT_ID_SILHOUETTE_CAMEO4
        cutter = Graphtec.SilhouetteCameo.__new__(Graphtec.SilhouetteCameo)
        cutter.hardware = {'product_id': product, 'name': 'test'}
        cutter.commands = None
        self.assertTrue(cutter.supports_interrupts())
        with mock.patch.object(factory, 'DEVICE_TABLE', []):
            self.assertFalse(factory.has_capability(product, 'cameo4'))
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
                self.assertIs(factory._match_bluetooth_hardware(text),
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
                    self.assertIs(cutter.hardware, expected)
                    cutter.__del__()
                    cutter.transport = None

    def test_unknown_usb_vendor_collision_retains_product_capability_behavior(self):
        cutter = Graphtec.SilhouetteCameo.__new__(Graphtec.SilhouetteCameo)
        cutter.hardware = {'vendor_id': factory.VENDOR_ID_GRAPHTEC,
                           'product_id': factory.PRODUCT_ID_SILHOUETTE_CAMEO5ALPHA,
                           'name': 'Unknown Graphtec device'}
        cutter.commands = None
        self.assertTrue(cutter.supports_interrupts())

    def test_factory_bluetooth_lookup_patch_points(self):
        hardware = {'product_id': 7, 'vendor_id': 2}
        regex = mock.Mock()
        regex.search.return_value = True
        with mock.patch.object(factory, 're', regex), \
             mock.patch.object(factory, 'DEVICE', [hardware]), \
             mock.patch.object(factory, 'BLUETOOTH_NAME_TO_PRODUCT_ID', [('TEST', 7)]):
            self.assertIs(factory._match_bluetooth_hardware(' example '), hardware)
        regex.search.assert_called_once_with('TEST', 'EXAMPLE')
        with mock.patch.object(factory, '_hardware_by_product_id', return_value=hardware) as lookup:
            self.assertIs(factory._match_bluetooth_hardware('CAMEO 5'), hardware)
            lookup.assert_called_once_with(factory.PRODUCT_ID_SILHOUETTE_CAMEO5)


if __name__ == '__main__':
    unittest.main()
