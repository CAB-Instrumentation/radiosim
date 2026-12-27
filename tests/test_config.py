import pathlib
import tempfile
import unittest

from radiosim import LampConfig, SimulationConfig

from .headless import HeadlessSim, make_config, make_params


class TestConfig(unittest.TestCase):
    def reload(self, config):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(pathlib.Path(tmp) / 'config.yaml')
            config.save_to_file(path)
            loaded = SimulationConfig()
            loaded.load_from_file(path)
        return loaded

    def test_saved_configuration_gives_the_same_result(self):
        params = make_params()
        config = make_config(params, 'HES50W', 'MR3', 'SCAO', [6, 6], power = 20)
        before = HeadlessSim(params).run(config)[1]
        after  = HeadlessSim(make_params()).run(self.reload(config))[1]
        self.assertEqual(before.tolist(), after.tolist())

    # Known errors: see the note in test_model.py

    @unittest.expectedFailure
    def test_configuration_made_in_code_can_be_loaded(self):
        # The default scale is a tuple, which SafeLoader rejects. In the GUI it
        # works because Qt turns the tuple into a list.
        self.reload(SimulationConfig())

    @unittest.expectedFailure
    def test_loaded_lamps_are_lamp_configs(self):
        # Loaded as SimulationConfig: saving them again loses their settings
        config = make_config(make_params(), 'HES50W', 'MR3', scale = [25, 25])
        self.assertIsInstance(self.reload(config).lamps['HES50W'], LampConfig)

    @unittest.expectedFailure
    def test_getordfl_returns_the_value(self):
        self.assertEqual(LampConfig().getordfl({'a': 1}, 'a', 0), 1)
