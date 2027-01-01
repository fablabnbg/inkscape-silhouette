import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

try:
    import wx
    import wx.lib.agw.ultimatelistctrl  # noqa: F401
    HAVE_GUI = wx.App.IsDisplayAvailable()
except ImportError:
    HAVE_GUI = False

RED, GREEN, BLUE = (255, 0, 0), (0, 255, 0), (0, 0, 255)
PRESET = {RED: 25, GREEN: 26, BLUE: 27}


@unittest.skipUnless(HAVE_GUI, "needs wxPython and a display")
class TestMultiPresets(unittest.TestCase):
    def setUp(self):
        from silhouette.ColorSeparation import ColorSeparation
        from silhouette.MultiFrame import MultiFrame

        # MultiFrame opens sendto_silhouette.inx relative to the cwd
        cwd = os.getcwd()
        os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
        self.addCleanup(os.chdir, cwd)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch('silhouette.MultiFrame.Dialog')
        self.dialog = patcher.start()
        self.addCleanup(patcher.stop)

        self.app = wx.App()
        options = types.SimpleNamespace(
            pickle_path=os.path.join(tmp.name, 'presets'),
            verbose=False, dry_run=True)
        self.colsep = ColorSeparation(
            colors=[RED, GREEN, BLUE], options=options, logger=mock.Mock())
        self.run_callback = mock.Mock()
        self.frame = MultiFrame(
            color_separation=self.colsep, logger=mock.Mock(),
            options=options, run_callback=self.run_callback)
        self.addCleanup(self.frame.Destroy)

    def save_preset(self, order):
        defaults = self.frame.notebook.get_defaults()
        self.colsep.save_preset('P', {
            'colors': list(order),
            'color_enabled': {c: True for c in order},
            'color_settings': {c: dict(defaults, pressure=PRESET[c])
                               for c in order}})

    def edit(self, row, pressure):
        self.frame.actions.Select(row)
        self.frame.notebook.set_values({'pressure': pressure})

    def pressure(self):
        return self.frame.notebook.get_values()['pressure']

    def test_load_replaces_selected_row(self):
        for order in ([RED, GREEN, BLUE], [BLUE, GREEN, RED]):
            for row in range(3):
                with self.subTest(order=order, row=row):
                    self.save_preset(order)
                    color = self.colsep.colors[row]
                    self.edit(row, 12)
                    self.frame.preset_chooser.SetValue('P')
                    self.frame.load_preset(None)
                    self.assertEqual(
                        self.colsep.colors[self.frame.selected], color)
                    self.assertEqual(self.pressure(), PRESET[color])
                    self.frame.run(None)
                    actions = self.run_callback.call_args[0][0]
                    self.assertEqual(
                        [(c, s['pressure']) for c, s in actions],
                        [(c, PRESET[c]) for c in order])

    def test_add_existing_name_changes_nothing(self):
        self.save_preset([BLUE, GREEN, RED])
        before = self.colsep.read_preset('P')
        self.edit(0, 12)
        self.edit(1, 13)
        self.frame.preset_chooser.SetValue('P')
        self.frame.add_preset(mock.Mock())
        self.dialog.info.assert_called_once()
        self.assertEqual(self.colsep.read_preset('P'), before)
        self.assertEqual(self.colsep.colors, [RED, GREEN, BLUE])
        self.assertEqual(self.colsep.color_settings[RED]['pressure'], 12)
        self.assertEqual((self.frame.selected, self.pressure()), (1, 13))

    def test_add_new_name_keeps_selection(self):
        self.edit(0, 12)
        self.frame.preset_chooser.SetValue('new')
        self.frame.add_preset(mock.Mock())
        saved = self.colsep.read_preset('new')
        self.assertEqual(saved['color_settings'][RED]['pressure'], 12)
        self.assertEqual(self.frame.selected, 0)

    def test_load_missing_name_changes_nothing(self):
        self.edit(0, 12)
        self.frame.preset_chooser.SetValue('missing')
        self.frame.load_preset(None)
        self.assertEqual((self.frame.selected, self.pressure()), (0, 12))


if __name__ == '__main__':
    unittest.main()
