"""Characterize the device table and lookup behavior.

These snapshots intentionally include absent optional values and table/list order.
They record the source, not necessarily the physical devices' specifications.
"""

import io
import unittest
from unittest import mock

from silhouette import DeviceFactory as factory


# name, vendor ID, product ID, and non-None hardware fields, in USB scan order.
DEVICE_SNAPSHOT = [
    ('Silhouette_Portrait', 0x0b4d, 0x1123, {'width_mm': 206, 'length_mm': 3000, 'regmark': True}),
    ('Silhouette_Portrait2', 0x0b4d, 0x1132, {'width_mm': 203, 'length_mm': 3000, 'regmark': True}),
    ('Silhouette_Portrait3', 0x0b4d, 0x113a, {'width_mm': 203, 'length_mm': 18290, 'regmark': True}),
    ('Silhouette_Portrait4', 0x0b4d, 0x113f, {'width_mm': 216, 'length_mm': 18290, 'regmark': True}),
    ('Silhouette_Cameo_Pro_MK-II', 0x0b4d, 0x1146, {'width_mm': 609, 'length_mm': 18290, 'regmark': True, 'quadregmarks': True}),
    ('Silhouette_Cameo', 0x0b4d, 0x1121, {'width_mm': 304, 'length_mm': 3000, 'margin_left_mm': 9.0, 'margin_top_mm': 1.0, 'regmark': True}),
    ('Silhouette_Cameo2', 0x0b4d, 0x112b, {'width_mm': 304, 'length_mm': 3000, 'margin_left_mm': 0.0, 'margin_top_mm': 0.0, 'regmark': True}),
    ('Silhouette_Cameo3', 0x0b4d, 0x112f, {'width_mm': 304.8, 'length_mm': 3000, 'margin_left_mm': 0.0, 'margin_top_mm': 0.0, 'regmark': True}),
    ('Silhouette_Cameo4', 0x0b4d, 0x1137, {'width_mm': 304.8, 'length_mm': 3000, 'margin_left_mm': 0.0, 'margin_top_mm': 0.0, 'regmark': True}),
    ('Silhouette_Cameo4_Plus', 0x0b4d, 0x1138, {'width_mm': 372, 'length_mm': 3000, 'margin_left_mm': 0.0, 'margin_top_mm': 0.0, 'regmark': True}),
    ('Silhouette_Cameo4_Pro', 0x0b4d, 0x1139, {'width_mm': 600, 'length_mm': 3000, 'margin_left_mm': 0.0, 'margin_top_mm': 0.0, 'regmark': True}),
    ('Silhouette_Cameo5', 0x0b4d, 0x1140, {'width_mm': 330.2, 'length_mm': 3000, 'margin_left_mm': 0.0, 'margin_top_mm': 0.0, 'regmark': True}),
    ('Silhouette_Cameo5_Plus', 0x0b4d, 0x1141, {'width_mm': 372, 'length_mm': 3000, 'margin_left_mm': 0.0, 'margin_top_mm': 0.0, 'regmark': True}),
    ('Silhouette_Cameo5_Alpha', 0x3844, 0x0001, {'width_mm': 330.2, 'length_mm': 3000, 'margin_left_mm': 0.0, 'margin_top_mm': 0.0, 'regmark': True, 'quadregmarks': True, 'max_pressure': 40}),
    ('Silhouette_Cameo5_Alpha_Plus', 0x3844, 0x0002, {'width_mm': 372, 'length_mm': 3000, 'margin_left_mm': 0.0, 'margin_top_mm': 0.0, 'regmark': True, 'quadregmarks': True, 'max_pressure': 40}),
    ('Craft_Robo_CC200-20', 0x0b4d, 0x110a, {'width_mm': 200, 'length_mm': 1000, 'regmark': True}),
    ('Craft_Robo_CC300-20', 0x0b4d, 0x111a, {}),
    ('Silhouette_SD_1', 0x0b4d, 0x111c, {}),
    ('Silhouette_SD_2', 0x0b4d, 0x111d, {}),
]

FEATURE_SNAPSHOT = {
    'PRODUCT_LINE_CAMEO4': [0x1137, 0x1138, 0x1139, 0x1140, 0x1141, 0x1146, 0x0001, 0x0002, 0x113a, 0x113f],
    'PRODUCT_LINE_CAMEO3_ON': [0x1137, 0x1138, 0x1139, 0x1140, 0x1141, 0x1146, 0x0001, 0x0002, 0x113a, 0x113f, 0x112f],
    'PRODUCTS_WITH_TWO_TOOLS': [0x1137, 0x1138, 0x1139, 0x1140, 0x1141, 0x1146, 0x0001, 0x0002, 0x112f],
    'PRODUCTS_WITH_AUTOBLADE_DEPTH': [0x1137, 0x1138, 0x1139, 0x1140, 0x1141, 0x1146, 0x0001, 0x0002, 0x113a, 0x113f, 0x112f, 0x1132],
}

BLUETOOTH_SNAPSHOT = [
    ('CAMEO 5 ALPHA PLUS', 0x0002),
    ('CAMEO 5 ALPHA', 0x0001),
    ('CAMEO 5 PLUS', 0x1141),
    ('CAMEO 5', 0x1140),
    ('CAMEO PRO MARK2', 0x1146),
    ('CAMEO 4 PLUS', 0x1138),
    ('CAMEO 4 PRO', 0x1139),
    (r'CAMEO ?4', 0x1137),
    (r'CAMEO ?3', 0x112f),
    (r'PORTRAIT ?4', 0x113f),
    (r'PORTRAIT ?3', 0x113a),
    (r'PORTRAIT ?2', 0x1132),
]


HARDWARE_FIELDS = ('name', 'vendor_id', 'product_id', 'width_mm', 'length_mm',
                   'margin_left_mm', 'margin_top_mm', 'regmark', 'quadregmarks', 'max_pressure')


def hardware_values(definition):
    return tuple(getattr(definition, field) for field in HARDWARE_FIELDS)


def snapshot_definition(name, vendor, product, fields):
    return factory.DeviceDefinition(name=name, vendor_id=vendor, product_id=product, **fields)


class DeviceBaselineTest(unittest.TestCase):
    def test_device_entries_and_order(self):
        expected = [hardware_values(snapshot_definition(name, vendor, product, fields))
                    for name, vendor, product, fields in DEVICE_SNAPSHOT]
        self.assertEqual([hardware_values(entry) for entry in factory.DEVICE_TABLE], expected)

    def test_feature_lists_and_membership(self):
        for feature, expected in FEATURE_SNAPSHOT.items():
            with self.subTest(feature=feature):
                capability = {
                    'PRODUCT_LINE_CAMEO4': 'cameo4', 'PRODUCT_LINE_CAMEO3_ON': 'cameo3_on',
                    'PRODUCTS_WITH_TWO_TOOLS': 'two_tools',
                    'PRODUCTS_WITH_AUTOBLADE_DEPTH': 'autoblade_depth',
                }[feature]
                actual = {entry.product_id for entry in factory.DEVICE_TABLE
                          if getattr(entry, capability)}
                self.assertEqual(actual, set(expected))

    def test_product_id_lookup_returns_hardware_values(self):
        for name, vendor, product, fields in DEVICE_SNAPSHOT:
            with self.subTest(device=name):
                expected = snapshot_definition(name, vendor, product, fields)
                actual = factory._hardware_by_product_id(product)
                self.assertIsInstance(actual, factory.DeviceDefinition)
                self.assertEqual(hardware_values(actual), hardware_values(expected))
        for unknown in (None, -1, 0xffff, '0x1137'):
            with self.subTest(product=unknown):
                self.assertIsNone(factory._hardware_by_product_id(unknown))

    def test_product_id_lookup_ignores_vendor_and_returns_first_collision(self):
        first = factory.DeviceDefinition(vendor_id=0x0b4d, product_id=1, name='first')
        second = factory.DeviceDefinition(vendor_id=0x3844, product_id=1, name='second')
        with mock.patch.object(factory, 'DEVICE_TABLE', [first, second]):
            self.assertEqual(factory._hardware_by_product_id(1), first)
        with mock.patch.object(factory, 'DEVICE_TABLE', [second, first]):
            self.assertEqual(factory._hardware_by_product_id(1), second)

    def test_bluetooth_patterns_and_priority_snapshot(self):
        self.assertEqual(factory.BLUETOOTH_NAME_TO_PRODUCT_ID, BLUETOOTH_SNAPSHOT)

    def test_bluetooth_each_pattern_case_suffix_and_search(self):
        examples = [
            ('CAMEO 5 ALPHA PLUS', 0x0002), ('CAMEO 5 ALPHA', 0x0001),
            ('CAMEO 5 PLUS', 0x1141), ('CAMEO 5', 0x1140),
            ('CAMEO PRO MARK2', 0x1146), ('CAMEO 4 PLUS', 0x1138),
            ('CAMEO 4 PRO', 0x1139), ('CAMEO 4', 0x1137),
            ('CAMEO4', 0x1137), ('CAMEO 3', 0x112f), ('CAMEO3', 0x112f),
            ('PORTRAIT 4', 0x113f), ('PORTRAIT4', 0x113f),
            ('PORTRAIT 3', 0x113a), ('PORTRAIT3', 0x113a),
            ('PORTRAIT 2', 0x1132), ('PORTRAIT2', 0x1132),
        ]
        for name, product in examples:
            for text in (name, '  ' + name.lower() + ' V1.02  ', 'prefix ' + name + '-serial'):
                with self.subTest(text=text):
                    self.assertEqual(factory._match_bluetooth_hardware(text),
                                     factory._hardware_by_product_id(product))
                    self.assertIsNotNone(factory._match_bluetooth_hardware(text))

    def test_bluetooth_global_pattern_priority_not_text_position(self):
        for text, product in [
            ('CAMEO 5 CAMEO 5 ALPHA PLUS', 0x0002),
            ('PORTRAIT 2 CAMEO 4', 0x1137),
            ('CAMEO 4 CAMEO 4 PRO', 0x1139),
            ('CAMEO 5 PLUS CAMEO 5 ALPHA', 0x0001),
        ]:
            with self.subTest(text=text):
                self.assertEqual(factory._match_bluetooth_hardware(text),
                                 factory._hardware_by_product_id(product))

    def test_bluetooth_unknown_and_unanchored_matches(self):
        for text in (None, '', '   ', 'unknown model', 'CAMEO 2', 'PORTRAIT 1', 'CAMEO  4'):
            with self.subTest(text=text):
                self.assertIsNone(factory._match_bluetooth_hardware(text))
        # Current regexes have no word or number boundaries.
        self.assertEqual(factory._match_bluetooth_hardware('notcameo 50'),
                         factory._hardware_by_product_id(0x1140))
        self.assertEqual(factory._match_bluetooth_hardware('PORTRAIT40'),
                         factory._hardware_by_product_id(0x113f))


class UsbLookupBaselineTest(unittest.TestCase):
    def find_device(self, available):
        connection = factory.DeviceConnectionFactory(io.StringIO(), dry_run=True)
        calls = []

        def find(**kwargs):
            calls.append(kwargs)
            if 'idProduct' in kwargs:
                return available.get((kwargs['idVendor'], kwargs['idProduct']))
            return next((device for (vendor, _), device in available.items()
                         if vendor == kwargs['idVendor']), None)

        with mock.patch.object(factory, 'sys_platform', 'linux'), \
             mock.patch.object(factory.usb.core, 'find', side_effect=find), \
             mock.patch.object(factory, 'usb_reset_needed', False):
            result = connection.find_usb_device()
        return connection.hardware, result, calls

    def test_each_usb_pair_and_scan_order(self):
        for index, (name, vendor, product, fields) in enumerate(DEVICE_SNAPSHOT):
            with self.subTest(device=name):
                device = mock.MagicMock(bus=1, address=2)
                device.is_kernel_driver_active.return_value = False
                hardware, found, calls = self.find_device({(vendor, product): device})
                self.assertIs(found, device)
                self.assertIsInstance(hardware, factory.DeviceDefinition)
                self.assertEqual(hardware_values(hardware),
                                 hardware_values(snapshot_definition(name, vendor, product, fields)))
                self.assertEqual(calls, [dict(idVendor=v, idProduct=p)
                                         for _, v, p, _ in DEVICE_SNAPSHOT[:index + 1]])

    def test_first_known_device_wins_even_if_another_is_available(self):
        first = mock.MagicMock(bus=1, address=2)
        last = mock.MagicMock(bus=1, address=3)
        first.is_kernel_driver_active.return_value = False
        hardware, found, calls = self.find_device({(0x0b4d, 0x111d): last,
                                                   (0x0b4d, 0x1123): first})
        self.assertIs(found, first)
        name, vendor, product, fields = DEVICE_SNAPSHOT[0]
        self.assertIsInstance(hardware, factory.DeviceDefinition)
        self.assertEqual(hardware_values(hardware),
                         hardware_values(snapshot_definition(name, vendor, product, fields)))
        self.assertEqual(calls, [{'idVendor': 0x0b4d, 'idProduct': 0x1123}])

    def test_cross_vendor_product_collision_uses_unknown_usb_fallback(self):
        device = mock.MagicMock(bus=1, address=2, idVendor=0x0b4d, idProduct=0x0001)
        device.is_kernel_driver_active.return_value = False
        hardware, found, calls = self.find_device({(0x0b4d, 0x0001): device})
        self.assertIs(found, device)
        self.assertEqual(hardware, factory.DeviceDefinition(
            name='Unknown Graphtec device  0x0001', vendor_id=0x0b4d, product_id=0x0001))
        self.assertEqual(factory._hardware_by_product_id(0x0001).name,
                         'Silhouette_Cameo5_Alpha')
        self.assertEqual(calls[-1], {'idVendor': 0x0b4d})
        self.assertEqual(len(calls), len(DEVICE_SNAPSHOT) + 1)

    def test_no_device_uses_dummy_after_fallback(self):
        hardware, found, calls = self.find_device({})
        self.assertIsNone(found)
        self.assertEqual(hardware, factory.DeviceDefinition(name='Crashtest Dummy Device'))
        self.assertEqual(calls[-1], {'idVendor': 0x0b4d})
        self.assertEqual(len(calls), len(DEVICE_SNAPSHOT) + 1)


if __name__ == '__main__':
    unittest.main()
