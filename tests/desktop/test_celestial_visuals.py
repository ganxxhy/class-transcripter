"""Regression tests for the decorative celestial projection and setup preview."""
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from estudio.presentation.desktop import sky, setup_state


class CelestialVisualTests(unittest.TestCase):
    def test_winter_and_summer_visible_arcs_span_the_scene(self):
        for month in (1, 3, 6, 9, 12):
            with self.subTest(month=month):
                start = datetime(2026, month, 15, tzinfo=timezone.utc)
                points = [sky.celestial_state(start + timedelta(minutes=5*i), 41.65, -.88)['sun']
                          for i in range(288)]
                visible = [p for p in points if p['altitude'] > 0]
                self.assertGreater(len(visible), 50)
                first, last = visible[0], visible[-1]
                apex = max(visible, key=lambda p: p['altitude'])
                self.assertLess(first['x'], .17)
                self.assertGreater(last['x'], .83)
                self.assertGreater(first['y'], .68)
                self.assertGreater(last['y'], .68)
                self.assertAlmostEqual(apex['x'], .5, delta=.01)
                self.assertLess(apex['y'], .20)
                self.assertTrue(all(a['x'] <= b['x'] for a, b in zip(visible, visible[1:])))

    def test_positions_bounded_for_both_bodies_including_poles(self):
        start = datetime(2026, 6, 21, tzinfo=timezone.utc)
        for lat in (-90, -80, -66, -41, 0, 41, 66, 80, 90):
            for i in range(0, 48, 2):
                state = sky.celestial_state(start + timedelta(hours=i/2), lat, 30)
                for name, point in state.items():
                    with self.subTest(lat=lat, body=name, sample=i):
                        self.assertTrue(all(math.isfinite(point[k]) for k in ('x', 'y', 'altitude')))
                        self.assertGreaterEqual(point['x'], .15-1e-9)
                        self.assertLessEqual(point['x'], .85+1e-9)
                        self.assertGreaterEqual(point['y'], .18-1e-9)
                        self.assertLessEqual(point['y'], .76+1e-9)
                        if name == 'moon':
                            self.assertTrue(0 <= point['illumination'] <= 1)

    def test_small_time_steps_do_not_move_visible_bodies_abruptly(self):
        start = datetime(2026, 11, 23, tzinfo=timezone.utc)
        for lat in (0, 41.65, 80, 90):
            for i in range(144):
                when = start + timedelta(minutes=10*i)
                a = sky.celestial_state(when, lat, -.88)
                b = sky.celestial_state(when + timedelta(seconds=8), lat, -.88)
                for name in ('sun', 'moon'):
                    if min(a[name]['altitude'], b[name]['altitude']) > 3:
                        with self.subTest(lat=lat, body=name, sample=i):
                            self.assertLess(abs(a[name]['x']-b[name]['x']), .01)
                            self.assertLess(abs(a[name]['y']-b[name]['y']), .01)

    def test_astronomical_altitude_and_phase_not_replaced_by_preview(self):
        # Reference output of the unchanged ephemeris at a fixed UTC instant.
        when = datetime(2026, 12, 1, 21, tzinfo=timezone.utc)
        state = sky.celestial_state(when, 41.65, -.88)
        self.assertAlmostEqual(state['moon']['altitude'], -32.3721, places=4)
        self.assertAlmostEqual(state['moon']['illumination'], .4453659785469093, places=8)
        self.assertFalse(state['moon']['waxing'])
        self.assertEqual(state['sun']['altitude'], sky.solar_altitude(when, 41.65, -.88))
        self.assertEqual(state['moon']['y'], .76)

    def test_setup_preview_shows_diagonal_solar_and_lunar_journey(self):
        actual = {'place': 'Zaragoza', 'altitude': -80}
        previews = [setup_state.preview_sky(i, actual) for i in range(9)]
        self.assertEqual(actual, {'place': 'Zaragoza', 'altitude': -80})
        self.assertTrue(all(p['preview'] and p['place'] == 'Zaragoza' for p in previews))
        suns = [p['celestial']['sun'] for p in previews]
        moons = [p['celestial']['moon'] for p in previews]
        self.assertTrue(all(suns[i]['x'] < suns[i+1]['x'] for i in range(6)))
        self.assertTrue(all(suns[i]['y'] > suns[i+1]['y'] for i in range(3)))
        self.assertTrue(all(suns[i]['y'] < suns[i+1]['y'] for i in range(3, 6)))
        self.assertTrue(all(m['altitude'] < -3 for m in moons[:7]))
        self.assertGreater(moons[7]['altitude'], 3)
        self.assertGreater(moons[8]['x'], moons[7]['x'])
        self.assertLess(moons[8]['y'], moons[7]['y'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
