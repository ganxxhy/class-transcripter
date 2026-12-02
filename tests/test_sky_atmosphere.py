"""Atmosphere visual contracts and a native QML smoke test."""
import importlib.util
import math
import os
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / 'src/estudio' / 'presentation/desktop' / 'SkyScene.qml'


class AtmosphereContracts(unittest.TestCase):
    def test_layer_order_and_bounded_star_field(self):
        qml = SCENE.read_text(encoding='utf-8')
        markers = ('id: ambient', 'id: starField', 'id: orb', 'id: cloud', 'id: drop')
        offsets = [qml.index(marker) for marker in markers]
        self.assertEqual(offsets, sorted(offsets))
        self.assertIn('Math.min(120, Math.round(width*height/6200))', qml)
        self.assertNotIn('Math.random(', qml)
        self.assertEqual(qml.count('Timer {'), 1)

    def test_cached_paints_and_motion_contract(self):
        qml = SCENE.read_text(encoding='utf-8')
        self.assertNotIn('onElapsedChanged: requestPaint()', qml)
        self.assertNotIn('Behavior on x', qml)
        self.assertNotIn('Behavior on y', qml)
        self.assertIn('motion && running && visible', qml)
        self.assertIn('scene.atmospheric.cloudSprites || scene.clouds', qml)
        self.assertIn('index < scene.clouds.length', qml)
        self.assertIn('c.fill(); c.clip()', qml)


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 not installed')
class AtmosphereQmlSmoke(unittest.TestCase):
    def test_day_night_weather_and_resize(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        os.environ.setdefault('QT_QUICK_BACKEND', 'software')
        from PySide6.QtCore import QUrl, qInstallMessageHandler
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtQuick import QQuickView
        from PySide6.QtTest import QTest

        app = QGuiApplication.instance() or QGuiApplication([])
        messages = []
        old_handler = qInstallMessageHandler(lambda mode, context, message: messages.append(str(message)))
        view = QQuickView()
        try:
            view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
            view.resize(900, 600)
            view.setSource(QUrl.fromLocalFile(str(SCENE)))
            self.assertEqual(view.status(), QQuickView.Status.Ready,
                             '\n'.join(e.toString() for e in view.errors()))
            root = view.rootObject()
            self.assertIsNotNone(root)
            root.setProperty('motion', False)
            view.show()
            QTest.qWait(80)

            def find(item, name):
                if item.objectName() == name:
                    return item
                for child in item.childItems():
                    result = find(child, name)
                    if result is not None:
                        return result
                return None

            stars = find(root, 'skyStarField')
            sun = find(root, 'sunAmbientLight')
            moon = find(root, 'moonAmbientLight')
            clouds = [find(root, f'skyCloud-{i}') for i in range(9)]
            for item in (stars, sun, moon, *clouds):
                self.assertIsNotNone(item)
            self.assertFalse(root.property('moving'))

            sprites = [dict(x=.35+i*.04, y=.15, scale=1, speed=1,
                            shape=i % 3, depth=.7) for i in range(9)]

            def state(day=False, cover=0., count=0, visibility=1., illumination=.75):
                alt = 35 if day else -30
                return dict(top='#80b4e8' if day else '#060B1A',
                            middle='#bbd5ee' if day else '#0B1530',
                            bottom='#e5edf5' if day else '#14223F',
                            dark=not day, altitude=alt, stars=0 if day else .8,
                            celestial=dict(sun=dict(x=.5, y=.18, altitude=alt),
                                           moon=dict(x=.34, y=.35, altitude=-20 if day else 35,
                                                     illumination=illumination, waxing=True)),
                            weather=dict(cloudCover=cover, clouds=sprites[:count],
                                         cloudSprites=sprites, visibility=visibility,
                                         precipitation='none', wind=.5))

            def apply(value):
                self.assertTrue(root.setProperty('skyState', value))
                QTest.qWait(120)

            apply(state())
            self.assertAlmostEqual(stars.opacity(), .8, places=5)
            self.assertAlmostEqual(moon.opacity(), .11*math.sqrt(.75), places=5)
            self.assertEqual(sun.opacity(), 0)
            self.assertTrue(all(not c.isVisible() for c in clouds))
            apply(state(illumination=0))
            self.assertEqual(moon.opacity(), 0)
            apply(state(cover=.88, count=8, visibility=.7))
            self.assertLess(stars.opacity(), .2)
            self.assertLess(moon.opacity(), .04)
            self.assertEqual(sum(c.isVisible() for c in clouds), 8)
            # Keep deterministic geometry across a weather change when the
            # same sprite identities are supplied and animation is disabled.
            before = (clouds[0].x(), clouds[0].y())
            apply(state(day=True, cover=.4, count=4))
            self.assertEqual(stars.opacity(), 0)
            self.assertEqual(moon.opacity(), 0)
            self.assertGreater(sun.opacity(), .05)
            self.assertEqual(sum(c.isVisible() for c in clouds), 4)
            self.assertEqual(before, (clouds[0].x(), clouds[0].y()))
            for w, h in ((220, 140), (1250, 780)):
                view.resize(w, h)
                QTest.qWait(100)
                self.assertTrue(24 <= stars.property('starCount') <= 120)
                self.assertLessEqual(sun.width(), 1000)
                self.assertGreater(sun.width(), 0)
            self.assertFalse([m for m in messages if 'SkyScene.qml' in m and
                              any(error in m for error in ('TypeError', 'ReferenceError', 'SyntaxError', 'Cannot assign'))],
                             '\n'.join(messages))
        finally:
            view.close()
            view.deleteLater()
            QTest.qWait(20)
            qInstallMessageHandler(old_handler)


if __name__ == '__main__':
    unittest.main(verbosity=2)
