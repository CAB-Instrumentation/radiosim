"""
Run the simulations of the GUI without opening a window.

The code that assembles a simulation lives in simui.SimUi.SimUI. HeadlessSim
borrows those methods, so the tests exercise the code the GUI runs and not a
copy of it. Only the window is replaced, by a stub that keeps the last plot.
"""

import types

from radiosim import LampConfig, Parameters, SimulationConfig, TemperatureConfig
from simui.SimUi import SimUI

# Black bodies used as sources for the paths that have no lamp by default
SKY_LAMP = 'Test sky (5800 K)'
FCU_LAMP = 'Test FCU (3000 K)'


class _WindowStub:
    def __init__(self):
        self.config = None
        self.x      = None
        self.y      = None

    def get_config(self):
        return self.config

    def get_x_axis_selection(self):
        return 'x', ''

    def get_y_axis_selection(self):
        return 'y', ''

    def get_custom_plot_label(self):
        return None

    def spectrum_plot(self, x, y, **kwargs):
        self.x, self.y = x, y

    def set_saturation_level(self, *args):
        pass

    def set_show_saturation(self, show):
        pass


class HeadlessSim:
    def __init__(self, params):
        self.params = params
        self.window = _WindowStub()

    def __getattr__(self, name):
        method = vars(SimUI).get(name)
        if not isinstance(method, types.FunctionType):
            raise AttributeError(name)
        return types.MethodType(method, self)

    def refresh_instrument_graph(self):
        pass # Needs the window and Graphviz

    def run(self, config):
        """Simulate and return what the GUI would plot: (x, y)"""
        self.window.config = config
        self.create_simulator()
        self.plot_spectrum_result()
        return self.window.x, self.window.y


def make_params():
    params = Parameters()
    params.load_defaults()
    params.load_black_body_lamp(SKY_LAMP, 5800, role = 'telescope')
    params.load_black_body_lamp(FCU_LAMP, 3000, role = 'MICADO')
    return params


def make_config(params, lamp, grating, aomode = 'MCAO', scale = (25, 25), power = None, **kwargs):
    """
    Noiseless electron rate per detector pixel with a single source on. The
    optical path follows from the role of the source. Extra arguments override
    attributes of SimulationConfig.
    """
    config = SimulationConfig()

    for name in params.get_temperatures():
        temp = TemperatureConfig()
        temp.temperature = params.get_temperature(name)
        config.set_temp_config(name, temp)

    # Lamps keep the last power they were given: always set it
    source            = params.get_lamp(lamp)
    lamp_config       = LampConfig()
    lamp_config.is_on = True
    lamp_config.fiber = 'No fiber'
    lamp_config.power = source.get_power() if power is None else power
    config.set_lamp_config(lamp, lamp_config)

    config.cal_select = not source.test_role('telescope')
    config.cal_source = 'MICADO' if source.test_role('MICADO') else 'HARMONI'
    config.grating    = grating
    config.aomode     = aomode
    config.scale      = scale
    config.type       = 'detector'
    config.y_axis     = 'dedt_Px'
    config.noisy      = False

    for key, value in kwargs.items():
        if not hasattr(config, key):
            raise AttributeError(key)
        setattr(config, key, value)

    return config
