import os
import shutil
import sys
import unittest
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import numpy as np
from PyQt6.QtWidgets import QMessageBox

from radiosim import Parameters, SimulationConfig
from simui.SimUi import SimUI


@unittest.skipIf(shutil.which('dot') is None, 'the Graphviz executable (dot) is not installed')
class TestGui(unittest.TestCase):
    def test_starts_and_plots(self):
        params = Parameters()
        params.load_defaults()

        # Errors are shown in modal dialogs, which would block the test. And an
        # exception in a slot would abort Python: collect it instead.
        def fail(dialog):
            raise AssertionError(dialog.text())

        errors = []
        with mock.patch.object(QMessageBox, 'exec', fail), \
             mock.patch.object(sys, 'excepthook', lambda *args: errors.append(args[1])):
            ui = SimUI()
            ui.apply_params(params)
            ui.set_config(SimulationConfig())
            ui.window.show()
            ui.app.processEvents()

            config = ui.window.get_config()
            config.cal_source = 'HARMONI'
            config.grating    = 'MR3'
            config.scale      = (25, 25)
            config.type       = 'detector'
            config.y_axis     = 'counts'
            config.lamps['HES100W'].is_on = True
            ui.set_config(config)
            ui.on_plot_spectrum()
            ui.app.processEvents()

            self.assertEqual(ui.config.grating, 'MR3')
            self.assertEqual(tuple(ui.config.scale), (25, 25))
            rate = ui.detsim.electronRatePerPixel(wl = np.linspace(1.5e-6, 1.7e-6, 10))
            self.assertGreater(rate.min(), 0)
            ui.window.hide()

        self.assertEqual(errors, [])
