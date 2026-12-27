"""Properties the model must keep, whatever its values are"""

import unittest

import numpy as np

from radiosim import TExpSimulator

from .headless import FCU_LAMP, SKY_LAMP, HeadlessSim, make_config, make_params
from .reference import GRATINGS, PATH_LAMPS, SCALES


class TestModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = make_params()

    def rate(self, *args, **kwargs):
        return HeadlessSim(self.params).run(make_config(self.params, *args, **kwargs))[1]

    def test_configurations_are_the_expected_ones(self):
        self.assertEqual(self.params.get_grating_names(), GRATINGS)
        self.assertEqual({m: self.params.get_scales(m) for m in self.params.get_ao_mode_names()}, SCALES)

    def test_scale_must_exist_in_the_ao_mode(self):
        for aomode, scale in ('MCAO', (3.9, 3.9)), ('HCAO', (25, 25)), ('SCAO', (4, 4)):
            with self.subTest(aomode = aomode, scale = scale):
                with self.assertRaisesRegex(Exception, 'not available'):
                    self.rate('HES100W', 'MR3', aomode, scale)

    def test_all_configurations_give_a_signal(self):
        for lamp in PATH_LAMPS:
            for grating in self.params.get_grating_names():
                for aomode in self.params.get_ao_mode_names():
                    for scale in self.params.get_scales(aomode):
                        with self.subTest(lamp = lamp, grating = grating, aomode = aomode, scale = scale):
                            rate = self.rate(lamp, grating, aomode, scale)
                            self.assertTrue(np.isfinite(rate).all())
                            self.assertTrue((rate >= 0).all())
                            self.assertGreater(np.median(rate), 0)

    def test_transmission_is_a_fraction(self):
        for name in self.params.transmission_types:
            for grating in GRATINGS if name == 'total_response' else GRATINGS[:1]:
                for lamp in PATH_LAMPS:
                    with self.subTest(name = name, grating = grating, lamp = lamp):
                        t = self.rate(lamp, grating, type = 'transmission', y_axis = name)
                        self.assertGreaterEqual(t.min(), 0)
                        self.assertLessEqual(t.max(), 1)

    def test_scao_dichroic_removes_light(self):
        for grating in GRATINGS:
            with self.subTest(grating = grating):
                self.assertLess(self.rate('HES100W', grating, 'SCAO').sum(),
                                self.rate('HES100W', grating, 'MCAO').sum())

    def test_signal_follows_spaxel_area(self):
        # Not exact: the solid angle uses the true angle, not the paraxial one
        for lamp in PATH_LAMPS:
            with self.subTest(lamp = lamp):
                ratio = self.rate(lamp, 'MR3', scale = (25, 25)) / self.rate(lamp, 'MR3', scale = (6, 6))
                np.testing.assert_allclose(ratio, (25 / 6) ** 2, rtol = .05)

    def test_signal_is_linear_with_lamp_power(self):
        # In MR2, where the thermal background is negligible
        half, full = (self.rate('HES100W', 'MR2', power = p) for p in (50, 100))
        np.testing.assert_allclose(full, 2 * half, rtol = 1e-6)

    def test_counts_reach_saturation_at_the_predicted_time(self):
        sim    = HeadlessSim(self.params)
        config = make_config(self.params, 'HES100W', 'LR1', y_axis = 'counts')
        wl, _  = sim.run(config)
        config.t_exp = sim.detsim.getMaxTexp(wl = wl * 1e-6, count_limit = config.saturation)[0]
        self.assertAlmostEqual(sim.run(config)[1].max(), config.saturation, places = 3)

    def test_saturation_time_distribution(self):
        # Faint signal, so that the time to saturation is long
        sim    = HeadlessSim(self.params)
        config = make_config(self.params, 'HES100W', 'LR1', power = .01, saturation = 2000)
        wl, rate = sim.run(config)
        texp   = TExpSimulator(sim.detsim, float(wl[rate.argmax()]) * 1e-6, config.saturation, 200)
        while not texp.done():
            texp.work()
        t, p = texp.get_result()
        self.assertAlmostEqual(np.sum(p) * (t[1] - t[0]), 1, places = 6)
        self.assertAlmostEqual(t[p.argmax()] / texp.get_texp_approx(), 1, delta = .01)

    def test_noise_is_centred_on_the_signal(self):
        clean, noisy = (self.rate('HES100W', 'LR1', y_axis = 'electrons', t_exp = .01, noisy = n)
                        for n in (False, True))
        self.assertAlmostEqual(noisy.mean() / clean.mean(), 1, delta = .01)

    # Known errors. When one is corrected its test passes, unittest reports an
    # "unexpected success" and the decorator has to be removed.

    @unittest.expectedFailure
    def test_curves_cover_the_band(self):
        # LR1: no data below 0.80 µm (filter) and 0.825 µm (equalizer)
        for grating in GRATINGS:
            passband, equalizer, _, wl_min, wl_max, _ = self.params.get_grating(grating)
            for curve in passband, equalizer:
                self.assertGreater(curve.get_t_matrix(np.linspace(wl_min, wl_max, 1000)).min(), 0,
                                   f'{grating}: {curve.get_label()}')

    @unittest.expectedFailure
    def test_dark_current_is_added(self):
        # CCDPixel reads dark_nir and dark_vis, but never adds them
        def background(dark):
            config = make_config(self.params, 'HES100W', 'LR1')
            config.lamps['HES100W'].is_on = False
            config.detector.dark_nir = dark
            return HeadlessSim(self.params).run(config)[1].mean()
        self.assertAlmostEqual(background(1.) - background(0.), 1, places = 3)

    @unittest.expectedFailure
    def test_pixel_signal_does_not_depend_on_the_plot_axis(self):
        # In frequency, all the pixels get the bandwidth of the central one
        wl, nu = (self.rate('HES100W', 'LR1', x_axis = x) for x in ('wavelength', 'frequency'))
        np.testing.assert_allclose(nu[::-1], wl, rtol = .02)
