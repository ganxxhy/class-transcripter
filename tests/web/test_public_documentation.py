"""Check local public-documentation references and web/desktop sky parity."""
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from estudio.presentation.desktop.sky import celestial_state


class SiteReferences(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.ids.add(attrs['id'])
        for name in ('href', 'src'):
            if name in attrs:
                self.links.append(attrs[name])
        if tag == 'script' and 'src' in attrs:
            self.scripts.append(attrs['src'])


class DocumentationTests(unittest.TestCase):
    def test_landing_resources_and_anchors(self):
        site = ROOT / 'docs/index.html'
        parser = SiteReferences()
        parser.feed(site.read_text(encoding='utf-8'))
        self.assertLess(parser.scripts.index('celestial.js'), parser.scripts.index('sky.js'))
        self.assertLess(parser.scripts.index('sky.js'), parser.scripts.index('controls.js'))
        self.assertIn('downloads.js', parser.scripts)
        for platform in ('windows', 'linux'):
            self.assertTrue({f'download-{platform}', f'download-{platform}-meta', f'download-{platform}-release'} <= parser.ids)
        for link in parser.links:
            url = urlsplit(link)
            if url.scheme or url.netloc:
                continue
            if url.path:
                self.assertTrue((site.parent / unquote(url.path)).exists(), link)
            elif url.fragment:
                self.assertIn(url.fragment, parser.ids, link)
        self.assertTrue({'inicio', 'como', 'horario', 'cielo', 'descargar', 'codigo'} <= parser.ids)

    def test_desktop_control_palette_and_layout(self):
        css = (ROOT / 'docs/controls.css').read_text(encoding='utf-8')
        appearance = (ROOT / 'src/estudio/presentation/desktop/appearance.py').read_text(encoding='utf-8')
        pairs = {'control-fill': 'control', 'control-hover': 'controlHover',
                 'control-pressed': 'controlPressed', 'control-menu': 'menu',
                 'control-selected': 'menuSelected', 'control-menu-hover': 'menuHover'}
        for web, desktop in pairs.items():
            self.assertEqual(set(re.findall(rf'--{web}:(#[0-9A-F]{{6}})', css)),
                             set(re.findall(rf'"{desktop}": "(#[0-9A-F]{{6}})"', appearance)))
        self.assertIn('grid-template-columns:repeat(2,minmax(0,1fr))', css)
        self.assertIn('.dial [data-sky-how]{grid-column:1/-1}', css)
        self.assertIn('.j-combo-trigger:focus-visible', css)
        self.assertIn('.j-combo-list[hidden]{display:none}', css)

    def test_markdown_links_to_repository_files(self):
        for path in [ROOT / 'README.md', *sorted((ROOT / 'docs').glob('*.md'))]:
            with self.subTest(path=path.name):
                content = path.read_text(encoding='utf-8')
                for link in re.findall(r'\]\(([^\s)]+)\)|(?:src|href)="([^"]+)"', content):
                    value = next(part for part in link if part)
                    url = urlsplit(value)
                    if not url.scheme and not url.netloc and url.path:
                        target = (path.parent / unquote(url.path)).resolve()
                        if target.is_relative_to(ROOT):
                            self.assertTrue(target.exists(), f'{path.name}: {value}')


@unittest.skipUnless(shutil.which('node'), 'Node.js not installed (optional web checks)')
class CelestialParityTests(unittest.TestCase):
    def node(self, source, *args):
        return subprocess.check_output(['node', '-e', source, *args], cwd=ROOT, text=True)

    def test_python_and_javascript_ephemerides(self):
        samples = []
        for month in (1, 3, 6, 9, 12):
            for hour in (0, 3, 6, 12, 18, 22):
                for lat, lon in ((41.65, -.88), (-33.87, 151.21), (89.9, 0), (0, 0)):
                    instant = datetime(2026, month, 2, hour, tzinfo=timezone.utc)
                    samples.append((instant.timestamp()*1000, lat, lon))
        results = json.loads(self.node('const c=require("./docs/celestial.js"); console.log(JSON.stringify(JSON.parse(process.argv[1]).map(a=>c.state(...a))))', json.dumps(samples)))
        for (ms, lat, lon), actual in zip(samples, results, strict=True):
            expected = celestial_state(datetime.fromtimestamp(ms/1000, timezone.utc), lat, lon)
            for body in ('sun', 'moon'):
                for key, value in expected[body].items():
                    with self.subTest(ms=ms, body=body, key=key, lat=lat):
                        if isinstance(value, bool):
                            self.assertEqual(value, actual[body][key])
                        else:
                            self.assertAlmostEqual(value, actual[body][key], places=5)

    def test_star_geometry_and_canvas_commands(self):
        source = r'''
const assert=require('node:assert/strict'), c=require('./docs/celestial.js');
const stars=c.stars(1280,720), small=c.stars(120,90);
assert.equal(stars.length,120);assert.equal(small.length,24);
assert.deepEqual(stars,c.stars(1280,720));
assert.ok(stars.every(s=>s.x>=0&&s.x<=1280&&s.y>=0&&s.y<=720&&s.radius>0));
assert.ok(stars.some(s=>s.bright>.92));
// Canvas command recording checks visibility, phase branches and bounded sizes.
// This does not substitute a browser rendering test.
let calls=[],ctx={};
for(const method of ['setTransform','clearRect','save','restore','translate','scale','fillRect','beginPath','arc','moveTo','lineTo','closePath','clip','fill'])ctx[method]=(...args)=>{assert.ok(args.every(Number.isFinite));calls.push([method,...args])};
for(const method of ['createLinearGradient','createRadialGradient'])ctx[method]=(...args)=>{assert.ok(args.every(Number.isFinite));calls.push([method,...args]);return {addColorStop(){}}};
let canvas={width:0,height:0,getContext:()=>ctx};
const sun={altitude:-45,x:.5,y:.76},moon={altitude:-30,x:.35,y:.76,illumination:.5,waxing:true};
c.paint(canvas,800,600,{sun,moon},'#060b1a',0,1);const hidden=calls.filter(a=>a[0]==='clip').length;assert.equal(hidden,0);
calls=[];c.paint(canvas,800,600,{sun,moon:{...moon,altitude:30}},'#060b1a',0,1);assert.equal(calls.filter(a=>a[0]==='clip').length,2);
assert.ok(calls.some(a=>a[0]==='lineTo'));
calls=[];c.paint(canvas,800,600,{sun:{...sun,altitude:30},moon},'#8ec5ff',0,1);assert.equal(calls.filter(a=>a[0]==='clip').length,1);
calls=[];c.paint(canvas,800,600,{sun,moon},'#060b1a',1,0);assert.equal(calls.filter(a=>a[0]==='arc').length,0);
'''
        self.node(source)

    def test_web_scene_with_mock_dom(self):
        subprocess.run(['node', str(ROOT / 'tests/fixtures/web_sky_smoke.cjs')], check=True)

    def test_web_controls_with_mock_dom(self):
        subprocess.run(['node', str(ROOT / 'tests/fixtures/web_controls_smoke.cjs')], check=True)

    def test_stable_release_downloads(self):
        subprocess.run(['node', str(ROOT / 'tests/fixtures/web_downloads_smoke.cjs')], check=True)

    def test_script_syntax(self):
        for file in ('celestial.js', 'sky.js', 'controls.js', 'downloads.js'):
            subprocess.run(['node', '--check', str(ROOT / 'docs' / file)], check=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
