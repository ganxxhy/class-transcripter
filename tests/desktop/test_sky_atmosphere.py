"""Atmosphere visual contracts and a native QML smoke test."""
import importlib.util
import math
import os
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCENE = ROOT / 'src/estudio' / 'presentation/desktop' / 'SkyScene.qml'


class AtmosphereContracts(unittest.TestCase):
    def test_layer_order_and_bounded_star_field(self):
        qml = SCENE.read_text(encoding='utf-8')
        markers = ('id: ambient', 'id: starField', 'id: orb', 'id: cloud', 'id: drop')
        offsets = [qml.index(marker) for marker in markers]
        self.assertEqual(offsets, sorted(offsets))
        self.assertIn('Math.min(120, Math.round(width*height/6200))', qml)
        self.assertNotIn('Math.random(', qml[qml.index('    Rectangle {'):])
        self.assertIn('id: lightningCanvas', qml)
        self.assertLess(qml.index('id: lightningCanvas'), qml.index('id: drop'))
        self.assertEqual(qml.count('Timer {'), 1)

    def test_storm_scheduler_and_particle_contract(self):
        qml = SCENE.read_text(encoding='utf-8')
        self.assertIn('lightning && moving && storm', qml)
        self.assertIn('onLightningAllowedChanged:', qml)
        self.assertIn('scene.strikeDelay(true,Math.random)', qml)
        self.assertIn('scene.strikeDelay(false,Math.random)', qml)
        self.assertIn('scene.rainElapsed += step', qml)
        self.assertIn('scene.rainHorizontalElapsed += step*scene.rainSlope', qml)
        self.assertIn('onStrikeShapeChanged: requestPaint()', qml)
        self.assertNotIn('scene.elapsed%23', qml)
        self.assertNotIn('onFlashRemainingMsChanged: requestPaint()', qml)

    def test_precipitation_distribution_and_preview_contract(self):
        qml = SCENE.read_text(encoding='utf-8')
        self.assertIn('scene.phase(particle,2)', qml)
        self.assertIn('scene.phase(particle,3)', qml)
        self.assertNotIn('particle*79.31', qml)
        self.assertNotIn('particle*47.73', qml)
        self.assertIn('width*height/rainReferenceArea*(compact ? 1.15 : 1)', qml)
        self.assertIn('scene.activeRainCount', qml)
        self.assertIn('rainSlope: -Math.tan(rainInclination*Math.PI/180)', qml)
        self.assertIn('rainInclination: -wind*maxRainAngle', qml)
        self.assertIn('scene.rainHorizontalElapsed*velocity', qml)
        self.assertNotIn('rainVelocityScale', qml)
        self.assertIn('rainScale: compact ? .85 : 1', qml)
        self.assertIn('interval: scene.compact ? 16 : 33', qml)
        self.assertIn('scene.clamp(now-lastTick,0,100)', qml)
        self.assertIn('shuffledSectors(Math.random,lastStrikeSector)', qml)
        self.assertIn('compact ? .62+random()*.20', qml)
        for name in ('SkyScene.qml', 'Setup.qml', 'SkyPreferences.qml'):
            self.assertNotIn('strikeBand', SCENE.with_name(name).read_text(encoding='utf-8'))
        preview = SCENE.with_name('SkyPreferences.qml').read_text(encoding='utf-8')
        self.assertIn('compact: true', preview)
        self.assertIn('implicitHeight: 192', preview)
        self.assertIn('Qt.AlignBottom; implicitHeight: 84', preview)

    def test_illustrative_wind_and_integrated_cloud_snow(self):
        import re
        import subprocess
        import shutil
        qml = SCENE.read_text(encoding='utf-8')
        self.assertIn('!!skyState.preview || !!atmospheric.demoWind', qml)
        self.assertIn('scene.windTravel += deltaMs/1000*scene.wind', qml)
        self.assertIn('scene.windTravel*(spec.speed || 1)*7', qml)
        self.assertIn('scene.windTravel*12', qml)
        self.assertNotIn('scene.elapsed*scene.wind', qml)
        if shutil.which('node'):
            web = (ROOT / 'docs/sky.js').read_text(encoding='utf-8')
            def functions(text):
                return '\n'.join(re.search(r'function '+name+r'\([^}]+}', text).group(0)
                                 for name in ('windRandom', 'demoWind'))

            qml_functions = functions(qml)
            web_functions = functions(web)
            subprocess.run(['node', '-e', qml_functions + """
                const assert=require('node:assert/strict');
                const qmlWind=demoWind;
                const webWind=(() => { """ + web_functions + """; return demoWind; })();
                const period=90,jitter=30;
                const start=20000000;
                for(const strength of [.25,.5,.9,1,-.9,0]) {
                    const seen=new Set();
                    for(let slot=start;slot<start+1000;slot++) {
                        const boundary=slot*period+windRandom(slot,0x51ed270b)*jitter;
                        const next=(slot+1)*period+windRandom(slot+1,0x51ed270b)*jitter;
                        assert.ok(next-boundary>=60 && next-boundary<=120);
                        const wind=qmlWind(strength,boundary,period,jitter);
                        assert.ok(Math.abs(wind)<=Math.abs(strength));
                        assert.equal(wind,webWind(strength,boundary,period,jitter));
                        assert.equal(wind,qmlWind(strength,boundary+0.001,period,jitter));
                        assert.equal(wind,qmlWind(strength,(boundary+next)/2,period,jitter));
                        assert.equal(wind,qmlWind(strength,next-0.001,period,jitter));
                        if(strength)assert.notEqual(wind,qmlWind(strength,next,period,jitter));
                        seen.add(wind);
                    }
                    if(strength)assert.ok(Math.max(...seen)>0 && Math.min(...seen)<0 && seen.size>990);
                    else assert.deepEqual([...seen],[0]);
                }
            """], check=True)

    def test_cross_platform_rain_profile(self):
        import re
        qml = SCENE.read_text(encoding='utf-8')
        web = (ROOT / 'docs/sky.js').read_text(encoding='utf-8')
        profile = dict(re.findall(r'(\w+):([\d.]+)', re.search(
            r'const RAIN_PROFILE=Object.freeze\(\{([^}]+)\}\)', web).group(1)))
        expected = dict(normalRainCount=190, stormRainCount=380,
                        rainReferenceArea=540000, rainMaxArea=8294400, baseRainSpeed=660,
                        stormSpeedMultiplier=2.15, maxRainAngle=14, windHoldSeconds=90, windJitterSeconds=30)
        self.assertEqual({key: float(value) for key, value in profile.items()}, expected)
        for key, value in expected.items():
            match = re.search(r'readonly property (?:int|real) '+key+r': ([\d.]+)', qml)
            self.assertIsNotNone(match, key)
            self.assertEqual(float(match.group(1)), value)
        self.assertIn('scene.baseRainSpeed/(2.8+scene.sample(particle,6)*1.5)', qml)
        self.assertIn('d.rainDuration=2.8+rainSample(i,6)*1.5', web)
        self.assertIn('RAIN_PROFILE.baseRainSpeed*l.stormSpeed*dt', web)
        self.assertIn("svgNode('svg',{'data-rain-viewport':''},div)", web)
        self.assertIn('Math.min(RAIN_PROFILE.rainMaxArea,width*height)/RAIN_PROFILE.rainReferenceArea', web)

    @unittest.skipUnless(__import__('shutil').which('node'), 'Node.js not installed')
    def test_rain_density_at_large_logical_sizes(self):
        import re
        import subprocess
        qml = SCENE.read_text(encoding='utf-8')
        web = (ROOT / 'docs/sky.js').read_text(encoding='utf-8')
        qml_area = re.search(r'readonly property real particleArea: ([^\n]+)', qml).group(1)
        web_area = re.search(r'const area=([^;]+);', web[web.index('function syncRain(l)'):]).group(1)
        subprocess.run(['node', '-e', """
            const assert=require('node:assert/strict');
            const rainReferenceArea=540000,rainMaxArea=8294400;
            const RAIN_PROFILE={rainReferenceArea,rainMaxArea};
            const qml=(width,height,compact)=>Math.round(380*(""" + qml_area + """));
            const web=(width,height)=>Math.round(380*(""" + web_area + """));
            for(const [w,h] of [[0,0],[600,192],[900,600],[1080,740],[1250,780],
                                 [1920,1080],[2560,1440],[3440,1440],[3840,2160],[7680,4320]]){
                const target=Math.round(380*Math.min(w*h,rainMaxArea)/rainReferenceArea);
                assert.equal(qml(w,h,false),target);
                assert.equal(web(w,h),target);
                const compact=Math.round(380*Math.min(w*h*1.15,rainMaxArea)/rainReferenceArea);
                assert.equal(qml(w,h,true),compact);
            }
            assert.equal(qml(1920,1080,false),1459);
            assert.equal(qml(3840,2160,false),5837);
            assert.equal(qml(7680,4320,false),5837);
            assert.equal(qml(600,192,true),93);
        """], check=True)

    def test_weather_override_and_default_lightning(self):
        import sys
        from datetime import datetime
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT / 'src'))
        from estudio.presentation.desktop import appearance, weather, sky, setup_state
        self.assertTrue(appearance.sky_preferences({})['lightning'])
        self.assertFalse(appearance.sky_preferences({'jornada_sky_lightning': False})['lightning'])
        cfg = {'ajustes': {'jornada_sky_lightning': False}}
        appearance.save_sky_preference(cfg, 'reset', True)
        self.assertTrue(appearance.preferences(cfg)['lightning'])
        for condition in weather.CONDITIONS:
            with patch.dict(os.environ, {'ESTUDIO_WEATHER_OVERRIDE': condition}):
                actual = sky.sky_state(datetime(2026, 12, 8, 12), weather_mode='clear')
                self.assertEqual(actual['weather']['condition'], condition)
                self.assertTrue(actual['weather']['demoWind'])
                for step in range(9):
                    self.assertEqual(setup_state.preview_sky(step, actual)['weather']['condition'], condition)
        self.assertEqual(weather.preview_samples()['storm']['intensity'], 1)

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
            # Compare rain and storm at the shared 900x600 reference area.
            view.resize(900, 600)
            QTest.qWait(100)
            wet = state(day=True, cover=.98, count=9)
            wet['weather'].update(precipitation='rain', intensity=.8, thunder=False)
            apply(wet)
            normal_density = root.property('rainDensity')
            normal_speed = root.property('rainSpeed')
            normal_drop = find(root, 'skyRain-0')
            normal_height = normal_drop.height()
            self.assertEqual(normal_density, 190)
            self.assertTrue(find(root, 'skyRain-151').isVisible())
            self.assertFalse(find(root, 'skyRain-152').isVisible())
            wet['weather']['thunder'] = True
            apply(wet)
            self.assertEqual(root.property('rainDensity'), 380)
            self.assertAlmostEqual(normal_drop.property('velocity'), 660/(2.8+((math.sin(127.1+6*311.7)*43758.5453)%1)*1.5), places=5)
            self.assertAlmostEqual(root.property('rainSpeed'), normal_speed*2.15)
            self.assertEqual(normal_drop.height(), normal_height)
            self.assertTrue(find(root, 'skyRain-379').isVisible())
            self.assertIsNone(find(root, 'skyRain-380'))
            # Larger scenes keep the same density per logical pixel instead
            # of saturating at the former 475-particle ceiling.
            for w, h in ((1080, 740), (1920, 1080), (2560, 1440)):
                view.resize(w, h)
                QTest.qWait(100)
                expected = math.floor(w*h*380/540000 + .5)
                self.assertEqual(root.property('activeRainCount'), expected)
                self.assertTrue(find(root, f'skyRain-{expected-1}').isVisible())
                extra = find(root, f'skyRain-{expected}')
                self.assertTrue(extra is None or not extra.isVisible())
            view.resize(900, 600)
            QTest.qWait(100)
            normal_drop = find(root, 'skyRain-0')
            # Every prefix starts spread across the viewport, including the
            # smaller particle budgets used by the compact preview.
            for count in (32, 80, 190, 380):
                bins = [[0]*4 for _ in range(4)]
                for i in range(count):
                    drop = find(root, f'skyRain-{i}')
                    x, y = drop.property('initialX'), drop.property('initialY')
                    self.assertTrue(0 <= x < 1 and 0 <= y < 1)
                    bins[int(y*4)][int(x*4)] += 1
                self.assertTrue(all(n > 0 for row in bins for n in row), bins)
            full_velocity = normal_drop.property('velocity')
            view.resize(600, 192)
            root.setProperty('compact', True)
            QTest.qWait(100)
            self.assertEqual(root.property('activeRainCount'), 93)
            self.assertTrue(find(root, 'skyRain-92').isVisible())
            self.assertTrue(find(root, 'skyRain-93') is None or not find(root, 'skyRain-93').isVisible())
            # Resizing the integer Repeater model may recreate its delegates.
            normal_drop = find(root, 'skyRain-0')
            self.assertIsNotNone(normal_drop)
            self.assertLess(normal_drop.height(), normal_height)
            self.assertAlmostEqual(normal_drop.property('velocity'), full_velocity)
            self.assertAlmostEqual(normal_drop.rotation(), -7)
            self.assertAlmostEqual(root.property('rainSlope'), math.tan(math.radians(7)))
            # Native JS runtime: a fixed angle until the next random hold.
            wet['weather']['demoWind'] = True
            root.setProperty('windClock', 1796731320.)
            apply(wet)
            wind = root.property('wind')
            self.assertGreater(wind, 0)
            root.setProperty('windClock', 1796731330.)
            self.assertEqual(root.property('wind'), wind)
            root.setProperty('windClock', 1796731410.)
            self.assertLess(root.property('wind'), 0)
            wet['weather'].pop('demoWind')
            apply(wet)
            self.assertAlmostEqual(root.property('wind'), .5)
            bolt = find(root, 'skyLightning')
            self.assertIsNotNone(bolt)
            self.assertFalse(bolt.isVisible())
            root.setProperty('lightning', True)
            self.assertFalse(root.property('lightningAllowed'))
            root.setProperty('motion', True)
            QTest.qWait(120)
            self.assertTrue(root.property('lightningAllowed'))
            vertical_before = root.property('rainElapsed')
            horizontal_before = root.property('rainHorizontalElapsed')
            QTest.qWait(80)
            dv = root.property('rainElapsed') - vertical_before
            dh = root.property('rainHorizontalElapsed') - horizontal_before
            self.assertGreater(dv, 0)
            self.assertAlmostEqual(dh/dv, -math.tan(math.radians(normal_drop.rotation())), places=5)
            self.assertGreater(root.property('nextStrikeMs'), 1600)
            self.assertLessEqual(root.property('nextStrikeMs'), 5000)
            self.assertFalse(bolt.isVisible())

            def trigger():
                # Force only the countdown; exercise the real timer and paint path.
                root.setProperty('nextStrikeMs', 1)
                for _ in range(10):
                    QTest.qWait(30)
                    if root.property('flashRemainingMs') > 0:
                        break
                self.assertGreater(root.property('flashRemainingMs'), 0)
                self.assertTrue(bolt.isVisible())
                self.assertGreater(root.property('nextStrikeMs'), 4700)
                self.assertLessEqual(root.property('nextStrikeMs'), 15000)

            def strike_shape():
                value = root.property('strike')
                shape = value.toVariant() if hasattr(value, 'toVariant') else value
                self.assertIn('points', shape)
                self.assertTrue(6 <= len(shape['points']) <= 9)
                self.assertEqual(len(shape['branch']), 3)
                self.assertEqual(shape['origin'], shape['points'][0])
                self.assertIn(shape['branch'][0], shape['points'][1:-1])
                for x, y in shape['points'] + shape['branch']:
                    self.assertTrue(0 <= x <= 1 and 0 <= y <= 1)
                self.assertTrue(all(a[1] < b[1] for a, b in zip(shape['points'], shape['points'][1:])))
                return shape

            origins = []
            for _ in range(6):
                trigger()
                shape = strike_shape()
                self.assertGreaterEqual(shape['points'][-1][1]-shape['points'][0][1], .61)
                origins.append(root.property('lastStrikeSector'))
            self.assertEqual(set(origins[:5]), set(range(5)))
            self.assertNotEqual(origins[4], origins[5])
            QTest.qWait(650)
            self.assertFalse(bolt.isVisible())
            root.setProperty('compact', False)
            view.resize(1250, 780)
            QTest.qWait(100)
            trigger()
            shape = strike_shape()
            self.assertGreaterEqual(shape['points'][-1][1]-shape['points'][0][1], .34)
            root.setProperty('running', False)
            self.assertFalse(bolt.isVisible())
            self.assertEqual(root.property('nextStrikeMs'), -1)
            frozen = root.property('elapsed')
            QTest.qWait(150)
            self.assertEqual(root.property('elapsed'), frozen)
            root.setProperty('running', True)
            QTest.qWait(100)
            trigger()
            root.setProperty('lightning', False)
            self.assertFalse(bolt.isVisible())
            self.assertEqual(root.property('flashRemainingMs'), 0)
            root.setProperty('lightning', True)
            QTest.qWait(100)
            trigger()
            root.setProperty('motion', False)
            self.assertFalse(bolt.isVisible())
            self.assertEqual(root.property('nextStrikeMs'), -1)
            root.setProperty('motion', True)
            QTest.qWait(100)
            trigger()
            wet['weather']['thunder'] = False
            apply(wet)
            self.assertFalse(bolt.isVisible())
            self.assertEqual(root.property('nextStrikeMs'), -1)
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
