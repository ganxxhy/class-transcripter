"""Regression and optional offscreen smoke tests for the native desktop."""
import ast
import copy
from datetime import date, datetime, timezone, timedelta
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import unittest
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agente"))
from desktop_qt import data, sky, weather, appearance, profile, diagnostics, summary_policy, system_accent, desktop_integration, title_bar
from desktop_qt.audio_meter import AudioBatcher
import tempfile
import numpy as np


def sample_config():
    return {"perfil": {"nombre": "Prueba", "estudios": ""}, "asignaturas": [{"id": "math", "nombre": "Matemáticas", "color": "#0E9F8E"}],
            "horario": [{"dia": "lunes", "inicio": "09:00", "fin": "10:00", "asignatura": "math", "aula": "Aula 1"}], "ajustes": {}}


def sample_records():
    return [{"id": "2026-11-23_090000_math", "asignatura": "math", "nombre_asignatura": "Matemáticas", "fecha": "2026-11-23", "duracion_s": 3600,
             "estado_resumen": "listo", "n_segmentos": 2, "en_curso": False,
             "resumen": {"titulo": "Álgebra", "resumen": "## Vectores\nContenido de prueba.", "destacados": [{"tipo": "entrega", "titulo": "Ejercicio", "fecha_iso": "2026-11-30"}, {"tipo": "examen", "titulo": "Parcial", "fecha_iso": "2026-12-01"}]}}]


class DataTests(unittest.TestCase):
    def test_procedural_weather_is_daily_deterministic_and_bounded(self):
        days = [date(2026, 1, 1) + timedelta(days=n) for n in range(365)]
        states = [weather.simulated(day) for day in days]
        self.assertEqual(set(weather.CONDITIONS), {state['condition'] for state in states})
        first = states[0]
        weather.simulated.cache_clear()
        self.assertEqual(first, weather.simulated(days[0]))
        for state in states:
            self.assertLessEqual(len(state['clouds']), 9)
            self.assertTrue(0 <= state['cloudCover'] <= 1)
            self.assertTrue(0 <= state['intensity'] <= 1)
        clear = weather.simulated(days[0], 'clear')
        self.assertEqual(clear['clouds'], [])
        self.assertEqual(clear['precipitation'], 'none')
        self.assertEqual(set(weather.preview_samples()), set(weather.CONDITIONS))

    def test_weather_evolves_during_day_without_rerolling_or_repositioning_clouds(self):
        days = [datetime(2026, 1, 1) + timedelta(days=n) for n in range(60)]
        changes = 0
        for day in days:
            states = [weather.simulated(day + timedelta(hours=h)) for h in range(0, 24, 3)]
            changes += len({state['condition'] for state in states}) > 1
            for i, state in enumerate(states):
                self.assertEqual(state, weather.simulated(day + timedelta(hours=i*3, minutes=59)))
                self.assertEqual(state['cloudSprites'], states[0]['cloudSprites'])
                self.assertEqual(state['wind'], states[0]['wind'])
                self.assertEqual(state['clouds'], state['cloudSprites'][:len(state['clouds'])])
                self.assertEqual(weather.simulated(day + timedelta(hours=i*3), 'clear')['precipitation'], 'none')
            weather.simulated.cache_clear()
            self.assertEqual(states[0], weather.simulated(day))
        self.assertGreater(changes, 30)
        now = days[0].replace(hour=18, tzinfo=timezone.utc)
        self.assertEqual(sky.sky_state(now)['weather'], weather.simulated(now))

    def test_sky_preview_controls_use_switches_and_no_internal_scene_clip(self):
        path = ROOT / 'agente' / 'desktop_qt'
        prefs = (path / 'SkyPreferences.qml').read_text(encoding='utf-8')
        setup = (path / 'Setup.qml').read_text(encoding='utf-8')
        scene = (path / 'SkyScene.qml').read_text(encoding='utf-8')
        self.assertIn('component Toggle : Switch', prefs)
        self.assertIn('property bool advancedOpen: false', prefs)
        self.assertIn('visible: options.advancedOpen', prefs)
        self.assertLess(prefs.index('objectName: "skyAdvancedOptions"'), prefs.index('objectName: "cardOpacitySlider"'))
        self.assertLess(prefs.index('objectName: "skyAdvancedOptions"'), prefs.index('objectName: "weatherRealOption"'))
        self.assertNotIn('protectedLeft', setup + scene)
        self.assertIn('fullBackgroundPreview: true', setup)
        self.assertIn('pageLoader.item.weatherPreview', setup)
        self.assertIn('property alias weatherPreview: setupSkyOptions.previewWeather', setup)

    def test_dropdowns_share_vector_chevron_and_advanced_section_is_disclosure(self):
        path = ROOT / 'agente' / 'desktop_qt'
        for file in ('Main.qml', 'Setup.qml', 'SkyPreferences.qml'):
            source = (path / file).read_text(encoding='utf-8')
            self.assertIn('indicator: Chevron {', source)
            self.assertNotRegex(source, r'indicator: Text\s*\{[^}]*[⌄⌃▼▾]')
        arrow = (path / 'Chevron.qml').read_text(encoding='utf-8')
        self.assertIn('onStrokeColorChanged: requestPaint()', arrow)
        self.assertIn('rotation: expanded ? 180 : 0', arrow)
        prefs = (path / 'SkyPreferences.qml').read_text(encoding='utf-8')
        self.assertIn('objectName: "skyAdvancedSection"', prefs)
        self.assertIn('onClicked: options.advancedOpen = !options.advancedOpen', prefs)
        self.assertIn('expanded: options.advancedOpen', prefs)
        self.assertNotIn('checkable: true', prefs)

    def test_weather_preferences_persist_and_real_mode_is_rejected(self):
        cfg = sample_config()
        for key, value in {'weatherMode': 'clear', 'cardOpacity': 72, 'cardSpacing': 24,
                           'skyMotion': False, 'lightning': True}.items():
            appearance.save_sky_preference(cfg, key, value)
            self.assertEqual(appearance.preferences(cfg)[key], value)
        previous = copy.deepcopy(cfg)
        with self.assertRaises(ValueError):
            appearance.save_sky_preference(cfg, 'weatherMode', 'real')
        self.assertEqual(previous, cfg)
        cfg['ajustes']['jornada_weather_mode'] = 'real'
        self.assertEqual(appearance.preferences(cfg)['weatherMode'], 'procedural')
        appearance.save_sky_preference(cfg, 'reset', True)
        self.assertEqual(appearance.sky_preferences(cfg['ajustes']), appearance.SKY_DEFAULTS)

    def test_translucent_card_contrast_for_extreme_backgrounds(self):
        for theme in ('light', 'dark'):
            for requested in (60, 87, 100):
                palette = appearance.palette({'theme': theme, 'accent': 'solar', 'cardOpacity': requested}, False, None, {'altitude': 0})
                amount = palette['cardOpacity'] / 100
                self.assertGreaterEqual(palette['cardOpacity'], requested)
                for endpoint in (0, 255):
                    bg = appearance._hex(tuple(x*amount+endpoint*(1-amount) for x in appearance._rgb(palette['surface'])))
                    for fg in ('ink', 'muted', 'accentInk'):
                        self.assertGreaterEqual(appearance.contrast(palette[fg], bg), 4.5)

    def test_real_weather_option_is_visibly_disabled_in_shared_preferences(self):
        path = ROOT / 'agente' / 'desktop_qt'
        source = (path / 'SkyPreferences.qml').read_text(encoding='utf-8')
        self.assertRegex(source, r'objectName: "weatherRealOption"; text: "Meteorología real · En desarrollo"\s+enabled: false; checked: false')
        for file in ('Main.qml', 'Setup.qml'):
            qml = (path / file).read_text(encoding='utf-8')
            self.assertIn('SkyPreferences {', qml)
            self.assertIn('SkyScene {', qml)

    def test_native_title_bar_follows_theme_and_accent_with_contrast(self):
        light = appearance.palette({"theme": "light", "accent": "jornada"}, False, None, {})
        dark = appearance.palette({"theme": "dark", "accent": "solar"}, False, None, {"altitude": 0})
        other = appearance.palette({"theme": "light", "accent": "system"}, False, "#8844CC", {})
        colors = [title_bar.caption_palette(palette) for palette in (light, dark, other)]
        self.assertEqual(len({bg for bg, _ in colors}), 3)
        for bg, fg in colors:
            self.assertGreaterEqual(appearance.contrast(bg, fg), 4.5)
        self.assertEqual(title_bar.colorref("#123456"), 0x563412)

    def test_native_title_bar_platform_fallback_and_atomic_colors(self):
        from unittest.mock import Mock, patch, call
        window = Mock()
        window.winId.return_value = 123
        theme = {"sidebar": "#F0F5FC", "accent": "#2563EB"}
        with patch.object(title_bar, "supported", return_value=False), patch.object(title_bar, "_set_attribute") as setter:
            self.assertFalse(title_bar.apply_title_bar(window, theme))
            setter.assert_not_called()
            window.winId.assert_not_called()
        with patch.object(title_bar, "supported", return_value=True), patch.object(title_bar, "_set_attribute", return_value=True) as setter:
            self.assertTrue(title_bar.apply_title_bar(window, theme))
            bg, fg = title_bar.caption_palette(theme)
            self.assertEqual(setter.call_args_list, [call(123, 35, title_bar.colorref(bg)), call(123, 36, title_bar.colorref(fg))])
        with patch.object(title_bar, "supported", return_value=True), patch.object(title_bar, "_set_attribute", side_effect=[True, False, True, True]) as setter:
            self.assertFalse(title_bar.apply_title_bar(window, theme))
            self.assertEqual(setter.call_args_list[-2:], [call(123, 35, 0xFFFFFFFF), call(123, 36, 0xFFFFFFFF)])

    def test_native_title_bar_reacts_to_appearance_and_visibility(self):
        from unittest.mock import Mock, patch, call
        window, controller = Mock(), Mock()
        controller.appearance = {"sidebar": "#F0F5FC", "accent": "#2563EB"}
        with patch.object(title_bar, "supported", return_value=True), patch.object(title_bar, "apply_title_bar") as apply:
            title_bar.bind_title_bar(window, controller)
            refresh = controller.appearanceChanged.connect.call_args.args[0]
            self.assertIs(refresh, window.visibilityChanged.connect.call_args.args[0])
            previous = controller.appearance
            controller.appearance = {"sidebar": "#152237", "accent": "#F69A66"}
            refresh()
            refresh(True)
            self.assertEqual(apply.call_args_list, [call(window, previous), call(window, controller.appearance), call(window, controller.appearance)])

    def test_desktop_preferences_are_independent_and_preserve_capture_policy(self):
        cfg = sample_config()
        prefs = desktop_integration.preferences(cfg)
        self.assertEqual(prefs["close"], "tray")
        self.assertEqual(prefs["startup"], "window")
        self.assertTrue(prefs["notifications"])
        self.assertFalse(prefs["categories"]["upcoming"])
        self.assertFalse(prefs["categories"]["warning"])
        desktop_integration.save_preference(cfg, "close", "exit")
        desktop_integration.save_preference(cfg, "startup", "tray")
        desktop_integration.save_preference(cfg, "summary", False)
        self.assertEqual(desktop_integration.preferences(cfg)["close"], "exit")
        self.assertEqual(desktop_integration.preferences(cfg)["startup"], "tray")
        self.assertFalse(desktop_integration.preferences(cfg)["categories"]["summary"])
        self.assertFalse(summary_policy.automatic_summaries(cfg))
        self.assertFalse(appearance.preferences(cfg)["autoStart"])
        with self.assertRaises(ValueError):
            desktop_integration.save_preference(cfg, "close", "invalid")

    def test_desktop_fallback_and_notification_filter(self):
        self.assertEqual(desktop_integration.window_mode("tray", False), "minimize")
        self.assertEqual(desktop_integration.window_mode("tray", True), "tray")
        self.assertEqual(desktop_integration.window_mode("window", False), "window")
        cfg = sample_config()
        prefs = desktop_integration.preferences(cfg)
        self.assertTrue(desktop_integration.should_notify(prefs, "recording", False))
        self.assertFalse(desktop_integration.should_notify(prefs, "recording", True))
        self.assertFalse(desktop_integration.should_notify(prefs, "warning", False))
        desktop_integration.save_preference(cfg, "backgroundOnly", False)
        self.assertTrue(desktop_integration.should_notify(desktop_integration.preferences(cfg), "recording", True))
        desktop_integration.save_preference(cfg, "notifications", False)
        self.assertFalse(desktop_integration.should_notify(desktop_integration.preferences(cfg), "recording", False))

    def test_linux_login_entry_is_isolated_and_removable(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            script = root / "path with spaces" / "qt_app.py"
            registration = desktop_integration.LoginRegistration(script, root / "test data", platform="linux", config_home=root)
            regular = desktop_integration.LoginRegistration(script, platform="linux", config_home=root)
            self.assertNotEqual(registration.path, regular.path)
            self.assertFalse(registration.enabled())
            registration.set(True)
            self.assertTrue(registration.enabled())
            text = registration.path.read_text(encoding="utf-8")
            self.assertIn("--desktop-autostart", text)
            self.assertIn("--data-dir", text)
            self.assertNotIn("--inicio", text)
            self.assertFalse(regular.enabled())
            self.assertIn("%%", desktop_integration.desktop_exec(["a%b"]))
            self.assertIn('"path with spaces"', desktop_integration.desktop_exec(["path with spaces"]))
            registration.set(False)
            registration.set(False)
            self.assertFalse(registration.enabled())
            self.assertFalse(registration.path.exists())

    def test_desktop_events_do_not_replay_history_or_duplicate_transitions(self):
        tracker = desktop_integration.EventTracker()
        now = datetime(2026, 11, 30, 8, 56)
        old = {"id":"old", "ready":True, "segments":3}
        idle = {"classId":"", "logs":["08:00:00 Error previo"]}
        self.assertEqual(tracker.observe(idle, {"classes":[old]}, now=now), [])
        active = {**idle, "classId":"new"}
        recording = {"id":"new", "active":True, "ready":False, "segments":0}
        model = {"classes":[old, recording]}
        self.assertEqual([x[0] for x in tracker.observe(active, model, now=now)], ["recording"])
        self.assertEqual(tracker.observe(active, model, now=now), [])
        model = {"classes":[old, {**recording, "active":False, "transcribing":True}]}
        self.assertEqual([x[0] for x in tracker.observe(idle, model, now=now)], ["recording"])
        model = {"classes":[old, {**recording, "active":False, "segments":4, "ready":True}]}
        self.assertEqual([x[0] for x in tracker.observe(idle, model, now=now)], ["transcription", "summary"])
        self.assertEqual(tracker.observe(idle, model, now=now), [])
        upcoming = {**model, "nextClass":{"date":"2026-11-30","start":"09:00","startMin":540,"subjectId":"math"}}
        log = {**idle, "logs":idle["logs"]+["08:56:00 No se pudo usar CUDA", "08:56:01 Error transcribiendo"]}
        self.assertEqual([x[0] for x in tracker.observe(log, upcoming, now=now)], ["warning", "error", "upcoming"])
        self.assertEqual(tracker.observe(log, upcoming, now=now), [])
        self.assertEqual(tracker.update_event("1.2.3")[0], "update")
        self.assertIsNone(tracker.update_event("1.2.3"))

    def test_linux_notification_service_is_independent_of_tray(self):
        from unittest.mock import patch
        with patch.object(desktop_integration.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run:
            self.assertTrue(desktop_integration.linux_notification_available())
            self.assertTrue(desktop_integration.linux_notification("Resumen listo", "Apuntes disponibles", "summary"))
            args = run.call_args.args[0]
            self.assertIn("org.freedesktop.Notifications.Notify", args)
            self.assertNotIn("org.kde.StatusNotifierWatcher", args)
            self.assertEqual(run.call_args.kwargs["timeout"], 3)
        with patch.object(desktop_integration.subprocess, "run", side_effect=FileNotFoundError):
            self.assertFalse(desktop_integration.linux_notification_available())
            self.assertFalse(desktop_integration.linux_notification("Aviso", "Texto", "warning"))

    def test_auto_summary_is_opt_in_and_keeps_manual_provider_independent(self):
        cfg = sample_config()
        provider = lambda _: True
        self.assertFalse(summary_policy.may_schedule(cfg, provider))
        self.assertTrue(provider(cfg))
        self.assertFalse(data.dashboard(cfg, [], set())["autoSummaries"])
        summary_policy.set_automatic_summaries(cfg, True)
        self.assertTrue(summary_policy.may_schedule(cfg, provider))
        self.assertFalse(summary_policy.may_schedule(cfg, lambda _: False))
        self.assertTrue(data.dashboard(cfg, [], set())["autoSummaries"])
        summary_policy.set_automatic_summaries(cfg, False)
        self.assertFalse(summary_policy.may_schedule(cfg, provider))

    def test_auto_summary_recovery_does_not_dispatch_and_respects_job_lock(self):
        from hashlib import sha256
        from infrastructure.file_lock import try_file_lock
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as folder:
            repo = Mock()
            repo.path = Path(folder) / "classes.sqlite3"
            repo.clases_abiertas_huerfanas.return_value = ["orphan"]
            repo.listar.return_value = [{"id": "pending", "estado_resumen": "pendiente"},
                                        {"id": "abandoned", "estado_resumen": "generando"},
                                        {"id": "running", "estado_resumen": "en_cola"}]
            repo.leer.return_value = {"estado_resumen": "generando"}
            session = SimpleNamespace(repository=repo, log=Mock())
            key = sha256(b"running").hexdigest()
            with try_file_lock(str(repo.path.parent / "summary-locks" / (key + ".lock"))) as owned:
                self.assertTrue(owned)
                summary_policy.recover_recordings(session)
            repo.cerrar.assert_called_once_with("orphan")
            repo.actualizar.assert_called_once_with("abandoned", estado_resumen="pendiente", error_resumen=None)

    def test_solar_button_text_contrast(self):
        for alt in (-30, -9, 0, 7, 8, 25):
            theme = appearance.palette({"theme": "sky", "accent": "solar"}, False, "#000000", {"dark": alt < 0, "altitude": alt})
            self.assertGreaterEqual(appearance.contrast(theme["onAccent"], theme["accent"]), 4.5)
            if alt >= 8:
                self.assertEqual(theme["onAccent"], "#FFFFFF")

    def test_primary_button_keeps_contrast_in_all_interaction_states(self):
        colors = ("#000000", "#FFFFFF", "#2563EB", "#88A8FF", "#F69A66", "#767676", "#777777", "#7C3AED", "#FF0000", "#00FF00")
        for theme in ("light", "dark"):
            for color in colors:
                with self.subTest(theme=theme, color=color):
                    result = appearance.palette({"theme": theme, "accent": "system"}, False, color, {})
                    for state in ("accent", "accentHover", "accentPressed"):
                        self.assertGreaterEqual(appearance.contrast(result["onAccent"], result[state]), 4.5)
                    self.assertNotEqual(result["accentHover"].lower(), result["accent"].lower())
                    self.assertNotEqual(result["accentPressed"].lower(), result["accent"].lower())
        qml = (ROOT / "agente" / "desktop_qt" / "Main.qml").read_text(encoding="utf-8")
        button = qml.split("component JButton : Button", 1)[1].split("component JField", 1)[0]
        self.assertIn("primary ? win.accentForeground", button)
        self.assertIn("down ? win.accentPressed : hovered ? win.accentHover", button)
        self.assertNotIn("foregroundFor(buttonFill)", button)

    def test_system_theme_and_saved_preferences(self):
        cfg = sample_config()
        self.assertEqual(appearance.preferences(cfg), {"theme": "sky", "accent": "solar", "autoStart": False, "statusPanel": "quick", **appearance.SKY_DEFAULTS})
        self.assertFalse(appearance.palette(appearance.preferences(cfg), True, "#8844CC", {"dark": False, "altitude": 20})["dark"])
        self.assertTrue(appearance.palette({"theme": "sky", "accent": "solar", "autoStart": False}, False, "#8844CC", {"dark": True, "altitude": -20})["dark"])
        appearance.save_preferences(cfg, "light", "solar")
        cfg["ajustes"]["jornada_auto_listen"] = True
        prefs = appearance.preferences(cfg)
        self.assertEqual(prefs, {"theme": "light", "accent": "solar", "autoStart": True, "statusPanel": "quick", **appearance.SKY_DEFAULTS})
        self.assertFalse(appearance.palette(prefs, True, "#8844CC", {})["dark"])
        self.assertNotEqual(appearance.palette(prefs, True, "#8844CC", {"altitude": -20})["accent"], appearance.palette(prefs, True, "#8844CC", {"altitude": 30})["accent"])
        with self.assertRaises(ValueError):
            appearance.save_preferences(cfg, "invalid", "solar")

    def test_linux_portal_accent_variants_and_missing_values(self):
        from unittest.mock import patch
        import subprocess
        valid = "(<<(double 0.125, 0.5, 1.0)>>,)"
        self.assertEqual(system_accent.parse_portal_accent(valid), "#2080ff")
        self.assertEqual(system_accent.parse_portal_accent("(<(0.0, 0.0, 0.0)>,)"), "#000000")
        for bad in ("", "(<uint32 1>,)", "(<(1.2, 0.5, 0.0)>,)", "(<<(-1.0, -1.0, -1.0)>>,)", "(<(nan, 0.0, 0.0)>,)", "(<(0.0, 0.0, 0.0)>>,)"):
            self.assertIsNone(system_accent.parse_portal_accent(bad))
        with patch.object(system_accent.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout=valid)) as run:
            self.assertEqual(system_accent.read_linux_accent(), "#2080ff")
            self.assertEqual(run.call_args.kwargs["timeout"], 1.5)
            self.assertIn("accent-color", run.call_args.args[0])
        with patch.object(system_accent.subprocess, "run", return_value=SimpleNamespace(returncode=1, stdout=valid)):
            self.assertIsNone(system_accent.read_linux_accent())
        for exc in (FileNotFoundError(), subprocess.TimeoutExpired("gdbus", 1.5)):
            with patch.object(system_accent.subprocess, "run", side_effect=exc):
                self.assertIsNone(system_accent.read_linux_accent())

    def test_linux_accent_cache_refreshes_without_busy_polling(self):
        clock = [0]
        results = iter(["#112233", None, "#8844cc"])
        cache = system_accent.LinuxAccentCache(lambda: next(results), lambda: clock[0])
        self.assertEqual(cache.read(), "#112233")
        clock[0] = 29
        self.assertEqual(cache.read(), "#112233")
        clock[0] = 30
        self.assertIsNone(cache.read())
        clock[0] = 60
        self.assertEqual(cache.read(), "#8844cc")

    def test_unavailable_accent_preserves_preference_and_uses_solar(self):
        cfg = sample_config()
        appearance.save_preferences(cfg, "sky", "system")
        prefs = appearance.preferences(cfg)
        for altitude in (-30, 2, 30):
            sky_colors = {**sky.palette(altitude), "altitude": altitude}
            solar = appearance.palette({**prefs, "accent": "solar"}, False, None, sky_colors)
            result = appearance.palette(prefs, False, None, sky_colors)
            self.assertFalse(result["systemAccentAvailable"])
            self.assertEqual(result["effectiveAccent"], "solar")
            self.assertEqual(result["accent"], solar["accent"])
            self.assertEqual(result["scrollAccent"], solar["scrollAccent"])
        self.assertEqual(appearance.preferences(cfg)["accent"], "system")
        available = appearance.palette(prefs, False, "#8844CC", {})
        self.assertTrue(available["systemAccentAvailable"])
        self.assertEqual(available["effectiveAccent"], "system")
        self.assertEqual(available["accent"], "#8844cc")

    def test_status_panel_preference_preserves_other_settings(self):
        cfg = sample_config()
        self.assertEqual(appearance.preferences(cfg)["statusPanel"], "quick")
        appearance.save_status_panel(cfg, "compact")
        appearance.save_preferences(cfg, "dark", "system")
        self.assertEqual(appearance.preferences(cfg)["statusPanel"], "compact")
        self.assertEqual(appearance.preferences(cfg)["theme"], "dark")
        with self.assertRaises(ValueError):
            appearance.save_status_panel(cfg, "bad")
        self.assertEqual(appearance.preferences(cfg)["statusPanel"], "compact")
        appearance.save_status_panel(cfg, "quick")
        self.assertEqual(appearance.preferences(cfg)["statusPanel"], "quick")
        cfg["ajustes"]["jornada_status_panel"] = None
        self.assertEqual(appearance.preferences(cfg)["statusPanel"], "quick")

    def test_activity_bar_colors_contrast(self):
        for dark in (True, False):
            palette = appearance.palette({"theme": "dark" if dark else "light", "accent": "solar"}, dark, "#8844CC", {})
            activity = palette["activity"]
            self.assertEqual(len({entry["background"] for entry in activity.values()}), len(activity))
            for entry in activity.values():
                for foreground in ("#C2D0E2", "#F2F5FA", "#E5EDF8", *(other["foreground"] for other in activity.values())):
                    self.assertGreaterEqual(appearance.contrast(foreground, entry["background"]), 4.5)

    def test_next_class_wraps_week_and_ignores_invalid_subjects(self):
        cfg = sample_config()
        cfg["horario"].append({"dia": "martes", "inicio": "08:00", "fin": "09:00", "asignatura": "missing"})
        def next_at(now):
            return data.dashboard(cfg, [], set(), now)["nextClass"]
        self.assertEqual(next_at(datetime(2026, 11, 23, 8, 0))["dayText"], "Hoy")
        self.assertEqual(next_at(datetime(2026, 11, 23, 9, 0))["date"], "2026-11-30")
        self.assertEqual(next_at(datetime(2026, 11, 29, 22, 0))["dayText"], "Mañana")
        self.assertEqual(next_at(datetime(2026, 11, 29, 22, 0))["subject"], "Matemáticas")
        cfg["horario"] = []
        self.assertEqual(next_at(datetime(2026, 11, 29, 22, 0)), {})

    def test_theme_accent_contrast(self):
        for mode in ("light", "dark"):
            for accent in ("#000000", "#FFFFFF", "#777777", "#FF8A00", "#2563EB", "#00FF00"):
                palette = appearance.palette({"theme": mode, "accent": "system"}, False, accent, {})
                self.assertGreaterEqual(appearance.contrast(palette["accentInk"], palette["surface"]), 4.5)
                self.assertGreaterEqual(appearance.contrast(palette["onAccent"], palette["accent"]), 4.5)
                self.assertGreaterEqual(appearance.contrast(palette["muted"], palette["surface"]), 4.5)

    def test_meter_has_fast_samples_without_changing_engine_batches(self):
        chunks = []
        meter = AudioBatcher(16000, lambda rate, chunk: chunks.append((rate, chunk)))
        samples = np.linspace(-.2, .2, 4400, dtype=np.float32)
        for i in range(0, len(samples), 400):
            meter.feed(samples[i:i+400])
            if i == 0:
                self.assertGreater(meter.level(), 0)
                self.assertEqual(chunks, [])
        self.assertEqual(len(chunks), 1)
        self.assertEqual(len(chunks[0][1]), 4000)
        meter.flush()
        meter.flush()
        self.assertEqual(len(chunks), 2)
        self.assertEqual(len(chunks[1][1]), 400)
        np.testing.assert_array_equal(np.concatenate([c for _, c in chunks]), samples)
        self.assertEqual(meter.level(meter.sample[0] + 1), 0)

    def test_meter_handles_nondivisible_driver_blocks(self):
        chunks = []
        meter = AudioBatcher(44100, lambda rate, chunk: chunks.append(chunk))
        samples = np.linspace(-.02, .02, 15119, dtype=np.float32)
        for i in range(0, len(samples), 1102):
            meter.feed(samples[i:i+1102])
        meter.flush()
        self.assertEqual([len(c) for c in chunks], [11025, 4094])
        np.testing.assert_array_equal(np.concatenate(chunks), samples)

    def test_avatar_is_local_normalized_and_rejects_traversal(self):
        from PIL import Image, PngImagePlugin
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input.png"
            meta = PngImagePlugin.PngInfo(); meta.add_text("private", "metadata")
            Image.new("RGB", (300, 180), "red").save(source, pnginfo=meta)
            name = profile.create_avatar(root, source)
            path = profile.avatar_path(root, name)
            self.assertIsNotNone(path)
            self.assertIsNone(profile.avatar_path(root, "../input.png"))
            self.assertIsNone(profile.avatar_path(root, "input.png"))
            with Image.open(path) as avatar:
                self.assertEqual(avatar.size, (256, 256))
                self.assertEqual(avatar.mode, "RGBA")
                self.assertEqual(avatar.getpixel((0, 0))[3], 0)
                self.assertEqual(avatar.getpixel((128, 128))[3], 255)
                self.assertNotIn("private", avatar.info)

    def test_class_processing_state_distinguishes_capture_and_final_transcription(self):
        record = dict(sample_records()[0], en_curso=True, estado_resumen="pendiente")
        cid = record["id"]
        self.assertEqual(data.class_state(record, cid)["status"], "En curso")
        closing = data.class_state(record, "other-class")
        self.assertEqual(closing["status"], "Transcribiendo")
        self.assertTrue(closing["processing"])
        self.assertFalse(closing["summaryProcessing"])
        record.update(en_curso=False, estado_resumen="en_cola")
        self.assertEqual(data.class_state(record, "")["status"], "En cola")
        record["estado_resumen"] = "generando"
        self.assertTrue(data.class_state(record, "")["summaryProcessing"])
        self.assertEqual(data.class_state(record, "")["status"], "Resumiendo")
        record["estado_resumen"] = "listo"
        self.assertTrue(data.class_state(record, "")["ready"])
        record["estado_resumen"] = "error"
        self.assertEqual(data.class_state(record, "")["status"], "Error")

    def test_transcript_segments_are_plain_text_with_real_timestamps(self):
        record = {"segmentos": [{"ini": 3665.9, "texto": "<html>literal</html>"}]}
        self.assertEqual(data.transcription_segments(record), [{"time": "01:01:05", "text": "<html>literal</html>"}])
        html = data.printable_html("## Tema\n**Concepto** <img src='file:///secret'>")
        self.assertIn("<b>Concepto</b>", html)
        self.assertNotIn("<img", html)

    def test_log_severity_and_editable_issue_payload(self):
        from urllib.parse import urlparse, parse_qs
        lines = ["19:00:00 Modelo listo: CPU", "19:00:01 No se pudo usar CUDA: cublas64_12.dll", "19:00:02 Error transcribiendo: no disponible"]
        self.assertEqual([x["level"] for x in diagnostics.entries(lines)], ["info", "warning", "error"])
        self.assertEqual(diagnostics.classify("Nueva clase: Error de cálculo"), "info")
        report = diagnostics.draft("Error transcribiendo: Bearer sk-FAKE123 a@private.example C:\\Users\\secretname\\model token=ABCDEF", "test-version", "6.8", model="small", device="cpu")
        self.assertIn("Modelo Whisper configurado: small", report["body"])
        for secret in ("sk-FAKE123", "private.example", "secretname", "ABCDEF"):
            self.assertNotIn(secret, report["body"])
        url = urlparse(diagnostics.issue_url(report["title"], report["body"]))
        self.assertEqual((url.scheme, url.netloc, url.path), ("https", "github.com", "/ganxxhy/class-transcripter/issues/new"))
        self.assertEqual(parse_qs(url.query)["body"], [report["body"]])
        with self.assertRaises(ValueError):
            diagnostics.draft(lines[0], "1", "6")

    def test_solar_defaults_preserve_explicit_system_preference(self):
        cfg = sample_config()
        self.assertEqual(appearance.preferences(cfg)["theme"], "sky")
        self.assertEqual(appearance.preferences(cfg)["accent"], "solar")
        appearance.save_preferences(cfg, "system", "system")
        self.assertEqual(appearance.preferences(cfg)["theme"], "system")
        self.assertTrue(appearance.palette(appearance.preferences(cfg), True, "#8844CC", {"dark": False})["dark"])

    def test_shadow_asset_has_transparent_center_and_diffuse_edges(self):
        from PIL import Image
        for theme in ("light", "dark"):
            with Image.open(ROOT / "agente" / "desktop_qt" / "assets" / f"card-shadow-{theme}.png") as im:
                self.assertEqual(im.mode, "RGBA")
                alpha = im.getchannel("A")
                self.assertEqual(alpha.getpixel((80, 80)), 0)
                self.assertGreater(alpha.getpixel((80, 139)), alpha.getpixel((80, 155)))
                self.assertGreater(sum(1 for count in alpha.histogram() if count), 20)

    def test_standard_audio_fallback_keeps_last_real_sample_until_next_block(self):
        meter = AudioBatcher(16000, lambda rate, chunk: None, .25)
        meter.feed(np.ones(4000, dtype=np.float32)*.05)
        self.assertGreater(meter.level(meter.sample[0]+.24), 0)
        self.assertEqual(meter.level(meter.sample[0]+.51), 0)

    def test_dashboard_uses_real_input(self):
        model = data.dashboard(sample_config(), sample_records(), {"2026-11-23_090000_math~0"}, datetime(2026, 11, 23, 9, 15))
        self.assertEqual(model["current"]["subject"], "Matemáticas")
        self.assertEqual(model["today"][0]["status"], "En curso")
        self.assertEqual(model["readyCount"], 1)
        self.assertEqual(model["stats"][-1]["seconds"], 3600)
        self.assertEqual([x["title"] for x in model["pending"]], ["Parcial"])
        self.assertEqual(model["name"], "Prueba")

    def test_empty_dashboard(self):
        model = data.dashboard({"asignaturas": [], "horario": [], "perfil": {}}, [], set(), datetime(2026, 11, 29, 18))
        self.assertEqual(model["classes"], [])
        self.assertEqual(model["current"], {})
        self.assertEqual(len(model["stats"]), 7)
        self.assertEqual(model["totalDuration"], "0 min")

    def test_winter_sky_in_zaragoza_is_dark_at_1830(self):
        local = datetime(2026, 11, 29, 18, 30, tzinfo=timezone(timedelta(hours=1)))
        result = sky.sky_state(local, "Zaragoza")
        self.assertTrue(result["dark"])
        self.assertLess(result["altitude"], -6)
        self.assertEqual(result["place"], "Zaragoza")
        self.assertEqual(result["top"], sky.sky_state(local.astimezone(timezone.utc), "Zaragoza")["top"])

    def test_solar_time_and_seasons(self):
        winter = datetime(2026, 11, 29, 18, 30, tzinfo=timezone(timedelta(hours=1)))
        summer = datetime(2026, 7, 1, 18, 30, tzinfo=timezone(timedelta(hours=2)))
        self.assertFalse(sky.sky_state(summer, "Zaragoza")["dark"])
        self.assertEqual(sky.sky_state(winter, zone="Europe/Madrid")["place"], "Madrid")
        self.assertEqual(sky.sky_state(winter, zone="Atlantic/Canary")["place"], "Las Palmas")

    def test_ip_location_is_approximate_and_validated(self):
        location = sky.validate_ip_location({"latitude": 41.6543, "longitude": -.8799, "city": "Zaragoza", "ip": "192.0.2.1"})
        self.assertEqual(location, {"latitude": 41.65, "longitude": -.88, "city": "Zaragoza"})
        now = datetime(2026, 11, 29, 18, 30, tzinfo=timezone(timedelta(hours=1)))
        result = sky.sky_state(now, "ip", "Europe/Madrid", location)
        self.assertEqual(result["place"], "Zaragoza (IP aprox.)")
        self.assertEqual(result["top"], sky.sky_state(now, "Zaragoza")["top"])
        self.assertEqual(sky.sky_state(now, "ip", "Europe/Madrid", {})["city"], "auto")
        for bad in ({"error": True}, {"latitude": 100, "longitude": 0}, {"latitude": float("nan"), "longitude": 0}):
            with self.assertRaises(ValueError):
                sky.validate_ip_location(bad)

    def test_schedule_validates_overlaps_and_subjects(self):
        cfg = sample_config()
        with self.assertRaises(ValueError):
            data.save_slot(cfg, -1, "lunes", "09:30", "10:30", "math", "")
        with self.assertRaises(ValueError):
            data.save_slot(cfg, -1, "lunes", "11:00", "10:30", "math", "")
        with self.assertRaises(ValueError):
            data.save_slot(cfg, -1, "lunes", "11:00", "12:00", "missing", "")
        with self.assertRaises(ValueError):
            data.save_slot(cfg, -1, "lunes", "25:00", "26:00", "math", "")
        data.save_slot(cfg, -1, "miércoles", "09:00", "10:00", "math", "")
        self.assertEqual(cfg["horario"][1]["dia"], "miercoles")
        data.save_slot(cfg, 0, "lunes", "10:00", "11:00", "math", "B")
        self.assertEqual(cfg["horario"][0]["inicio"], "10:00")

    def test_edit_preserves_subject_id_and_references(self):
        cfg = sample_config()
        data.add_subject(cfg, "Álgebra", "#2563EB", "math")
        self.assertEqual(cfg["asignaturas"][0]["id"], "math")
        self.assertEqual(cfg["horario"][0]["asignatura"], "math")
        with self.assertRaises(ValueError):
            data.add_subject(cfg, "algebra", "#2563EB")
        with self.assertRaises(ValueError):
            data.remove_subject(cfg, "math", [])
        cfg["horario"] = []
        with self.assertRaises(ValueError):
            data.remove_subject(cfg, "math", sample_records())
        data.remove_subject(cfg, "math", [])
        self.assertEqual(cfg["asignaturas"], [])

    def test_import_atomic_and_idempotent(self):
        cfg = sample_config()
        payload = {"asignaturas": [{"id": "m", "nombre": "Matematicas"}, {"id": "p", "nombre": "Programación"}], "horario": [
            {"dia": "lunes", "inicio": "09:00", "fin": "10:00", "asignatura": "m"},
            {"dia": "martes", "inicio": "08:00", "fin": "09:00", "asignatura": "p"}]}
        self.assertEqual(data.import_schedule(cfg, json.dumps(payload)), 1)
        self.assertEqual(cfg["asignaturas"][0]["id"], "math")
        self.assertEqual(data.import_schedule(cfg, json.dumps(payload)), 0)
        original = copy.deepcopy(cfg)
        payload["horario"].append({"dia": "martes", "inicio": "08:30", "fin": "09:30", "asignatura": "m"})
        with self.assertRaises(ValueError):
            data.import_schedule(cfg, json.dumps(payload))
        self.assertEqual(cfg, original)

    def test_document_escapes_markup_and_formats_transcription(self):
        record = sample_records()[0]
        record["segmentos"] = [{"ini": 65, "texto": "Texto real"}]
        self.assertIn("## Vectores", data.class_document(record))
        self.assertEqual(data.transcription_text(record), "[01:05]  Texto real")
        html = data.printable_html("# Título\n<img src='file:///secret'>\n## Apartado\n- dato")
        self.assertIn("<h1>Título</h1>", html)
        self.assertNotIn("<img", html)
        self.assertIn("&lt;img", html)

    def test_arc_uses_qml_text_and_explicit_visibility_handler(self):
        qml = (ROOT / "agente" / "desktop_qt" / "Main.qml").read_text(encoding="utf-8")
        arc = qml.split("component DayArc : Canvas", 1)[1].split("component Wave", 1)[0]
        self.assertIn("model: arc.tickMinutes", arc)
        self.assertIn("font.family: monoFont", arc)
        self.assertNotIn("fillText(", arc)
        self.assertRegex(qml, r"onVisibilityChanged:\s*function\(\)")
        self.assertIn("win.visibility !== Window.Minimized", qml)

    def test_detail_bindings_are_qualified_and_block_has_no_trailing_semicolon(self):
        qml = (ROOT / "agente" / "desktop_qt" / "Main.qml").read_text(encoding="utf-8")
        # QML statement blocks differ from JavaScript expression bindings:
        # a semicolon after a completed handler block is invalid QML.
        self.assertNotRegex(qml, r"\}\s*;\s*[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*\s*:")
        detail = qml.split("id: classDetailCard", 1)[1].split("id: schedulePage", 1)[0]
        for name in ("summaryBusy", "transcriptBusy", "visibleText", "showSkeleton"):
            self.assertRegex(detail, rf"property (?:bool|string) {name}:")
            # All references (other than the declaration itself) must use the
            # component id: Card aliases its default children into a layout.
            self.assertNotRegex(detail, rf"(?<![.\w]){name}\b(?!\s*:)")
        self.assertIn("property bool transcriptBusy: !!detail.id", detail)
        self.assertIn("&& !!cfg.localSummaries", qml)

    def test_scrollbar_uses_accent_with_sky_contrast(self):
        for altitude in (-60, -14, -7, -2.5, 2, 8, 20, 90):
            sky_colors = {**sky.palette(altitude), "altitude": altitude}
            for theme in ("sky", "light", "dark"):
                for accent in ("#2563EB", "#FF8A00", "#8844CC", "#FFFFFF", "#000000", "#88A8FF"):
                    p = appearance.palette({"theme": theme, "accent": "system"}, False, accent, sky_colors)
                    for key in ("top", "middle", "bottom"):
                        for track in (0, .08, .14):
                            background = sky.mix(sky_colors[key], accent, track)
                            self.assertGreaterEqual(appearance.contrast(p["scrollAccent"], background), 3)
        day = appearance.palette({"theme": "sky", "accent": "solar"}, False, "#2563EB", {**sky.palette(30), "altitude": 30})
        night = appearance.palette({"theme": "sky", "accent": "solar"}, False, "#2563EB", {**sky.palette(-30), "altitude": -30})
        self.assertNotEqual(day["scrollAccent"], night["scrollAccent"])
        self.assertEqual(night["scrollAccent"].lower(), night["accent"].lower())

    def test_shared_scrollbar_uses_overflow_not_pointer_activity(self):
        qml = (ROOT / "agente" / "desktop_qt" / "Main.qml").read_text(encoding="utf-8")
        shared = qml.split('objectName: "pageScroll"', 1)[1].split('id: pageLoader', 1)[0]
        self.assertIn("contentHeight: pageColumn.implicitHeight", shared)
        self.assertIn("policy: scroll.hasOverflow ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff", shared)
        self.assertIn("visible: scroll.hasOverflow", shared)
        self.assertIn("width: scroll.width; height: implicitHeight", shared)
        self.assertNotIn("verticalBar.active ?", shared)
        self.assertIn("Qt.rgba(win.accent.r, win.accent.g, win.accent.b", shared)
        self.assertIn(" : win.scrollAccent", shared)

    def test_qml_calls_only_declared_backend_methods(self):
        path = ROOT / "agente" / "desktop_qt"
        qml = (path / "Main.qml").read_text(encoding="utf-8")
        module = ast.parse((path / "controller.py").read_text(encoding="utf-8"))
        controller = next(n for n in module.body if isinstance(n, ast.ClassDef) and n.name == "DesktopController")
        methods = {n.name for n in controller.body if isinstance(n, ast.FunctionDef)}
        for name in set(re.findall(r"\bbackend\.([A-Za-z_]\w*)\s*\(", qml)):
            self.assertIn(name, methods, f"Missing backend method {name}")
        for asset in (path / "icons").glob("*.svg"):
            self.assertTrue(asset.stat().st_size > 30)
        self.assertNotIn("QtWebEngine", qml)


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 not installed; install agente/requirements.txt")
class QtSmokeTests(unittest.TestCase):
    def test_load_and_navigate_native_qml(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ.setdefault("QT_QUICK_BACKEND", "software")
        from PySide6.QtCore import QUrl, QCoreApplication, qInstallMessageHandler
        from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine
        from shiboken6 import delete, isValid
        from PySide6.QtQuickControls2 import QQuickStyle
        from PySide6.QtWidgets import QApplication
        from desktop_qt.controller import DesktopController
        from desktop_qt.icon_provider import IconProvider
        from PySide6.QtCore import QSize, QObject, QMetaObject, QPointF, Qt
        from PySide6.QtTest import QTest
        QQuickStyle.setStyle("Basic")
        app = QApplication.instance() or QApplication([])
        from PySide6.QtGui import QIcon
        from desktop_qt.desktop_runtime import DesktopRuntime
        icon_source = SimpleNamespace(icon=QIcon(str(ROOT / "agente" / "desktop_qt" / "icons" / "sun.svg")))
        error_pixmap = DesktopRuntime._status_icon(icon_source, "error").pixmap(64, 64).toImage()
        record_pixmap = DesktopRuntime._status_icon(icon_source, "recording").pixmap(64, 64).toImage()
        # The centre of the red error badge is white; the recording badge stays red.
        self.assertGreater(error_pixmap.pixelColor(50, 50).green(), 200)
        self.assertLess(record_pixmap.pixelColor(50, 50).green(), 150)
        session = SimpleNamespace(repository=object(), motor=SimpleNamespace(activo=False, _hilo_trans=None), finish_session=lambda: None)
        controller = DesktopController(session, SimpleNamespace(cargar=sample_config), object(), device_choices=[])
        controller._model = data.dashboard(sample_config(), sample_records(), set(), datetime(2026, 11, 23, 9, 15))
        controller._settings = {"devices": [{"value": "cpu", "label": "CPU"}], "chat": {"accounts": [], "active": "", "connected": False}, "model": "small", "device": "cpu", "startMargin": 5, "breakMargin": 15, "endMargin": 10}
        engine = QQmlApplicationEngine()
        provider = IconProvider()
        engine.addImageProvider("jornada-icons", provider)
        icon = provider.requestImage("home/ff00aa", QSize(), QSize(64, 64))
        self.assertTrue(any(icon.pixelColor(x, y).alpha() > 200 and icon.pixelColor(x, y).red() > 200 and icon.pixelColor(x, y).blue() > 100 for x in range(64) for y in range(64)))
        warnings = []
        engine.warnings.connect(lambda errors: warnings.extend(str(e.toString()) for e in errors))
        QQmlEngine.setObjectOwnership(controller, QQmlEngine.ObjectOwnership.CppOwnership)
        engine.rootContext().setContextProperty("backend", controller)
        for key in ("uiFont", "displayFont", "monoFont"):
            engine.rootContext().setContextProperty(key, "Sans Serif")
        # Qt can report binding errors from its destructor after the last
        # engine.warnings signal. Capture messages through teardown too.
        previous_handler = qInstallMessageHandler(lambda _kind, _context, message: warnings.append(str(message)))
        try:
            try:
                engine.load(QUrl.fromLocalFile(str(ROOT / "agente" / "desktop_qt" / "Main.qml")))
                self.assertTrue(engine.rootObjects(), "QML load failed: " + "\n".join(warnings))
                window = engine.rootObjects()[0]
                for theme in ("light", "dark"):
                    controller._model["appearance"]["theme"] = theme
                    controller._update_appearance()
                    controller.modelChanged.emit()
                    self.assertEqual(window.property("darkTheme"), theme == "dark")
                    for page in ("Inicio", "Clases", "Horario", "Grabaciones", "Resúmenes", "Tareas", "Exámenes", "Estadísticas", "Ajustes", "Registro"):
                        self.assertTrue(window.setProperty("page", page))
                        for _ in range(3):
                            QCoreApplication.processEvents()
                window.setProperty("page", "Ajustes")
                QTest.qWait(50)
                real_weather = window.findChild(QObject, "weatherRealOption")
                self.assertIsNotNone(real_weather)
                self.assertFalse(real_weather.property("enabled"))
                self.assertIn("En desarrollo", real_weather.property("text"))
                advanced = window.findChild(QObject, "skyAdvancedOptions")
                advanced_toggle = window.findChild(QObject, "skyAdvancedToggle")
                prefs = window.findChild(QObject, "mainSkyPreferences")
                self.assertIsNotNone(advanced)
                self.assertIsNotNone(advanced_toggle)
                self.assertFalse(advanced.property("visible"))
                self.assertFalse(real_weather.property("visible"))
                self.assertTrue(prefs.setProperty("advancedOpen", True))
                QTest.qWait(30)
                self.assertTrue(advanced.property("visible"))
                self.assertTrue(real_weather.property("visible"))
                self.assertFalse(real_weather.property("enabled"))
                prefs.setProperty("advancedOpen", False)
                QTest.qWait(30)
                self.assertFalse(advanced.property("visible"))
                # Hybrid systems expose both acceleration options; AMD-only enables Vulkan.
                controller._ready = True
                controller._snapshot["loading"] = False
                controller.busyChanged.emit()
                controller.changed.emit()
                for vendors, enabled in ((["amd"], (False, False, True)), (["intel", "nvidia"], (True, True, True)), ([], (False, False, False))):
                    controller._settings["hardware"] = {
                        "vendors": vendors,
                        "nvidia": {"detected": "nvidia" in vendors, "canInstall": "nvidia" in vendors, "text": "CUDA"},
                        "intel": {"detected": "intel" in vendors, "canInstall": "intel" in vendors, "text": "OpenVINO"},
                        "vulkan": {"detected": bool({"amd", "intel"}.intersection(vendors)), "canInstall": bool({"amd", "intel"}.intersection(vendors)), "text": "Vulkan"},
                    }
                    controller.settingsChanged.emit()
                    QTest.qWait(50)
                    card = window.findChild(QObject, "accelerationCard")
                    self.assertIsNotNone(card)
                    for button_name, expected in zip(("installNvidiaButton", "installIntelButton", "installVulkanButton"), enabled):
                        button = window.findChild(QObject, button_name)
                        self.assertIsNotNone(button, button_name)
                        self.assertEqual(button.property("enabled"), expected, button_name)
                for available in (False, True, False):
                    controller.setDesktopAvailability(available, available)
                    QTest.qWait(30)
                    close_picker = window.findChild(QObject, "closeBehaviorPicker")
                    startup_picker = window.findChild(QObject, "startupBehaviorPicker")
                    self.assertIsNotNone(close_picker)
                    self.assertIsNotNone(startup_picker)
                    self.assertEqual(list(close_picker.property("disabledIndexes").toVariant() if hasattr(close_picker.property("disabledIndexes"), "toVariant") else close_picker.property("disabledIndexes")), [] if available else [0])
                    self.assertEqual(list(startup_picker.property("disabledIndexes").toVariant() if hasattr(startup_picker.property("disabledIndexes"), "toVariant") else startup_picker.property("disabledIndexes")), [] if available else [1])
                controller._desktop_update({"close": "ask"})
                controller.requestClose()
                QTest.qWait(50)
                choice = window.findChild(QObject, "closeChoiceDialog")
                self.assertIsNotNone(choice)
                self.assertTrue(choice.property("visible"))
                QMetaObject.invokeMethod(choice, "reject")
                controller._desktop_update({"close": "tray"})
                # Exercise a Linux desktop with and without a published accent,
                # even when this smoke test runs on Windows or offscreen.
                original_cache = controller._accent_cache
                original_linux_accent = controller._linux_accent
                original_mode = controller._model["appearance"]["accent"]
                controller._accent_cache = system_accent.LinuxAccentCache()
                window.setProperty("page", "Ajustes")
                controller._model["appearance"]["accent"] = "system"
                for native_color in (None, "#8844cc", None):
                    controller._linux_accent = native_color
                    controller._update_appearance()
                    controller.modelChanged.emit()
                    QTest.qWait(50)
                    picker = window.findChild(QObject, "accentPicker")
                    notice = window.findChild(QObject, "systemAccentNotice")
                    self.assertIsNotNone(picker)
                    self.assertIsNotNone(notice)
                    self.assertEqual(picker.property("currentIndex"), 0)
                    self.assertEqual(notice.property("visible"), native_color is None)
                    self.assertEqual("no disponible" in picker.property("currentText"), native_color is None)
                    self.assertEqual(controller.appearance["effectiveAccent"], "solar" if native_color is None else "system")
                controller._accent_cache = original_cache
                controller._linux_accent = original_linux_accent
                controller._model["appearance"]["accent"] = original_mode
                controller._update_appearance()
                controller.modelChanged.emit()
                # The shared page scrollbar remains visible without pointer
                # interaction, follows the scroll position and hides on short pages.
                for theme in ("light", "dark"):
                    controller._model["appearance"]["theme"] = theme
                    controller._update_appearance()
                    controller.modelChanged.emit()
                    window.setProperty("page", "Ajustes")
                    QTest.qWait(120)
                    viewport = window.findChild(QObject, "pageScroll")
                    page_bar = window.findChild(QObject, "pageScrollBar")
                    self.assertIsNotNone(viewport)
                    self.assertIsNotNone(page_bar)
                    self.assertGreater(viewport.property("contentHeight"), viewport.property("height"))
                    self.assertTrue(page_bar.property("visible"))
                    self.assertLess(page_bar.property("size"), 1)
                    QTest.qWait(900)
                    self.assertTrue(page_bar.property("visible"))
                    thumb = page_bar.findChild(QObject, "pageScrollThumb")
                    self.assertIsNotNone(thumb)
                    self.assertEqual(thumb.property("opacity"), 1)
                    if not page_bar.property("hovered") and not page_bar.property("pressed"):
                        self.assertEqual(thumb.property("color"), window.property("scrollAccent"))
                    # No reload: changing the accent updates the existing thumb.
                    from PySide6.QtGui import QColor
                    original_accent = controller._model["appearance"]["accent"]
                    original_sky = controller._model["sky"]
                    controller._model["appearance"]["accent"] = "solar"
                    controller._model["sky"] = {**original_sky, **sky.palette(-30), "altitude": -30}
                    controller._update_appearance()
                    controller.modelChanged.emit()
                    QCoreApplication.processEvents()
                    self.assertEqual(window.property("scrollAccent"), QColor(controller.appearance["scrollAccent"]))
                    if not page_bar.property("hovered") and not page_bar.property("pressed"):
                        self.assertEqual(thumb.property("color"), window.property("scrollAccent"))
                    controller._model["appearance"]["accent"] = original_accent
                    controller._model["sky"] = original_sky
                    controller._update_appearance()
                    controller.modelChanged.emit()
                    QCoreApplication.processEvents()
                    overflow = viewport.property("contentHeight") - viewport.property("height")
                    viewport.setProperty("contentY", overflow / 2)
                    QCoreApplication.processEvents()
                    self.assertGreater(page_bar.property("position"), 0)
                    window.setProperty("page", "Exámenes")
                    QTest.qWait(120)
                    self.assertLessEqual(viewport.property("contentHeight"), viewport.property("height"))
                    self.assertFalse(page_bar.property("visible"))
                    self.assertAlmostEqual(viewport.property("contentY"), 0, delta=1)
                # All three placements mirror the same persisted preference.
                for page in ("Grabaciones", "Clases", "Resúmenes", "Ajustes"):
                    window.setProperty("page", page)
                    QTest.qWait(50)
                    switch = window.findChild(QObject, "autoSummarySwitch")
                    self.assertIsNotNone(switch, page)
                    for enabled in (True, False):
                        controller._model["autoSummaries"] = enabled
                        controller.modelChanged.emit()
                        QCoreApplication.processEvents()
                        self.assertEqual(switch.property("checked"), enabled)
                    track = switch.findChild(QObject, "autoSummaryTrack")
                    self.assertIsNotNone(track)
                    self.assertGreater(track.property("width"), track.property("height"))
                    self.assertIsNone(controller._future, "Model synchronization must not save preferences")
                # Both sidebar modes, footer task transitions and simultaneous
                # background work without starting a microphone or provider.
                window.setProperty("page", "Inicio")
                controller._ready = True
                controller._snapshot.update(loading=False, modelReady=True, status="Parado", active=False, recording=False, draining=False, mode="", pending=0)
                controller.changed.emit()
                QTest.qWait(50)
                self.assertEqual(window.property("activityKind"), "idle")
                panel = window.findChild(QObject, "statusPanel")
                secondary = window.findChild(QObject, "statusSecondaryAction")
                bar = window.findChild(QObject, "activityBar")
                self.assertIsNotNone(panel)
                self.assertIsNotNone(bar)
                self.assertTrue(secondary.property("visible"))
                quick_height = panel.property("height")
                controller._model["appearance"]["statusPanel"] = "compact"
                controller.modelChanged.emit()
                QTest.qWait(50)
                self.assertFalse(secondary.property("visible"))
                self.assertLess(panel.property("height"), quick_height)
                controller._model["appearance"]["statusPanel"] = "quick"
                controller.modelChanged.emit()
                QTest.qWait(50)
                self.assertTrue(secondary.property("visible"))
                controller._summary_running = True
                controller._summary_target_id = sample_records()[0]["id"]
                controller.busyChanged.emit()
                QTest.qWait(50)
                self.assertEqual(window.property("activityKind"), "summary")
                self.assertEqual(window.property("primaryStatusAction"), "Abrir clase")
                summary_color = bar.property("color")
                controller._snapshot.update(active=True, recording=True, mode="manual", subject="Matemáticas")
                controller.changed.emit()
                QTest.qWait(50)
                self.assertEqual(window.property("activityKind"), "recording")
                self.assertNotEqual(bar.property("color"), summary_color)
                controller._snapshot.update(active=False, recording=False, draining=True, mode="")
                controller.changed.emit()
                QTest.qWait(50)
                self.assertEqual(window.property("activityKind"), "transcription")
                controller._summary_running = False
                controller._summary_target_id = ""
                controller.busyChanged.emit()
                controller._snapshot.update(active=True, recording=False, draining=True, mode="auto")
                controller.changed.emit()
                QTest.qWait(50)
                self.assertEqual(window.property("activityKind"), "auto")
                self.assertEqual(window.property("secondaryStatusAction"), "Desactivar automático")
                controller._snapshot.update(active=False, recording=False, draining=False, mode="", loading=True, modelReady=False)
                controller.changed.emit()
                QTest.qWait(50)
                self.assertEqual(window.property("activityKind"), "loading")
                controller._snapshot.update(loading=False, modelReady=False)
                controller.changed.emit()
                QTest.qWait(50)
                self.assertEqual(window.property("activityKind"), "error")
                controller._snapshot.update(modelReady=True)
                controller.changed.emit()
                QTest.qWait(50)
                self.assertEqual(window.property("activityKind"), "idle")
                # Check that left click navigates, right click opens the panel,
                # and both detail views work without touching a real recording store.
                profile_button = window.findChild(QObject, "profileButton")
                popup = window.findChild(QObject, "profilePanel")
                self.assertIsNotNone(profile_button)
                self.assertIsNotNone(popup)
                window.setProperty("page", "Inicio")
                QCoreApplication.processEvents()
                self.assertTrue(QMetaObject.invokeMethod(profile_button, "clicked"))
                QTest.qWait(120)
                self.assertEqual(window.property("page"), "Ajustes")
                self.assertFalse(popup.property("visible"))
                center = profile_button.mapToScene(QPointF(profile_button.width() / 2, profile_button.height() / 2)).toPoint()
                QTest.mouseClick(window, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, center)
                QTest.qWait(120)
                self.assertTrue(popup.property("visible"))
                self.assertTrue(popup.property("pinned"))
                self.assertGreater(popup.property("height"), 180)
                circle = profile_button.findChild(QObject, "avatarCircle")
                self.assertIsNotNone(circle)
                self.assertAlmostEqual(circle.property("width"), circle.property("height"))
                QMetaObject.invokeMethod(popup, "close")
                QCoreApplication.processEvents()
                window.setProperty("page", "Clases")
                rec = sample_records()[0]
                rec["segmentos"] = [{"ini": 1, "texto": "Texto real <b>literal</b>"}]
                cid = rec["id"]
                controller._detail_id = cid
                controller._detail = {"id": cid, "title": "Álgebra", "subject": "Matemáticas", "date": rec["fecha"], "subjectId": "math", **data.class_state(rec, ""), "summary": data.class_document(rec), "summaryHtml": data.printable_html(data.class_document(rec)), "transcript": data.transcription_text(rec), "segments": data.transcription_segments(rec), "error": ""}
                controller.detailChanged.emit()
                QTest.qWait(100)
                # Exercise the actual foreground of the summary button on the daytime sky.
                controller._settings["localSummaries"] = True
                controller.settingsChanged.emit()
                controller._model["appearance"]["accent"] = "solar"
                controller._model["sky"]["altitude"] = 25
                controller._update_appearance()
                controller.modelChanged.emit()
                QTest.qWait(50)
                generate = window.findChild(QObject, "generateSummaryButton")
                self.assertIsNotNone(generate)
                self.assertTrue(generate.property("enabled"))
                self.assertEqual(generate.property("buttonInk").name(), "#ffffff")
                label = generate.findChild(QObject, "buttonLabel")
                self.assertIsNotNone(label)
                self.assertEqual(label.property("color").name(), "#ffffff")
                self.assertGreaterEqual(appearance.contrast(generate.property("buttonInk").name(), generate.property("buttonFill").name()), 4.5)
                # Pressing the button must not flip the foreground color.
                self.assertTrue(generate.setProperty("down", True))
                QCoreApplication.processEvents()
                self.assertEqual(generate.property("buttonInk").name(), "#ffffff")
                self.assertGreaterEqual(appearance.contrast(generate.property("buttonInk").name(), generate.property("buttonFill").name()), 4.5)
                generate.setProperty("down", False)
                tabs = window.findChild(QObject, "classTabs")
                self.assertIsNotNone(tabs)
                self.assertTrue(tabs.setProperty("currentIndex", 1))
                self.assertEqual(tabs.property("currentIndex"), 1)

                # Repeater delegates belong to the Qt Quick visual tree. Their
                # QObject ownership tree need not match their visual parent.
                def visible_segments():
                    pending = [window.contentItem()]
                    found = []
                    while pending:
                        item = pending.pop()
                        if not item.isVisible():
                            continue
                        if item.objectName() == "segmentText":
                            found.append(item)
                        pending.extend(reversed(item.childItems()))
                    return found

                segments = []
                for _ in range(40):
                    QTest.qWait(25)
                    segments = visible_segments()
                    if segments:
                        break
                self.assertEqual(len(segments), 1,
                                 "Expected one visible transcript delegate in the visual tree.\n"
                                 + "\n".join(warnings))
                self.assertEqual(segments[0].property("text"), "Texto real <b>literal</b>")
                tabs.setProperty("currentIndex", 0)
                controller._summary_running = True
                controller._summary_target_id = cid
                controller.busyChanged.emit()
                QTest.qWait(100)
                self.assertTrue(window.findChild(QObject, "classSkeleton").property("visible"))
                controller._summary_running = False
                controller._summary_target_id = ""
                controller.busyChanged.emit()
                controller.closeClass()
                QTest.qWait(100)
                self.assertFalse(window.findChild(QObject, "classSkeleton").property("visible"))
                # Re-enter the library with no selected class. Hidden detail
                # components still evaluate bindings during navigation.
                window.setProperty("page", "Inicio")
                QCoreApplication.processEvents()
                window.setProperty("page", "Clases")
                QTest.qWait(100)
                self.assertFalse(window.findChild(QObject, "classSkeleton").property("visible"))
                # Startup automatic listening now requests consent instead of invoking capture.
                controller._auto_pending = True
                controller._tick()
                QTest.qWait(50)
                auto_permission = window.findChild(QObject, "autoPermission")
                self.assertIsNotNone(auto_permission)
                self.assertTrue(auto_permission.property("visible"))
                self.assertIsNone(controller._future)
                self.assertTrue(QMetaObject.invokeMethod(auto_permission, "reject"))
                QTest.qWait(50)
                self.assertFalse(auto_permission.property("visible"))
                self.assertFalse(controller._snapshot["active"])
                self.assertIsNone(controller._future)
                # Open and close dialogs without invoking real capture or account operations.
                for name in ("modeDialog", "subjectEdit", "recordingPermission", "autoPermission"):
                    popup = window.findChild(QObject, name)
                    self.assertIsNotNone(popup, name)
                    self.assertTrue(QMetaObject.invokeMethod(popup, "open"))
                    QCoreApplication.processEvents()
                    if name in ("recordingPermission", "autoPermission"):
                        self.assertGreaterEqual(popup.property("width"), 600)
                        self.assertGreater(popup.property("width"), popup.property("height"))
                    self.assertTrue(QMetaObject.invokeMethod(popup, "close"))
                    QCoreApplication.processEvents()
                window.setProperty("allowClose", True)
                window.close()
            finally:
                try:
                    controller.shutdown()
                finally:
                    delete(engine)
                QCoreApplication.processEvents()
            self.assertTrue(isValid(controller), "The QML engine must not own the Python controller")
            self.assertFalse(isValid(engine))
            fatal = [line for line in warnings if any(x in line for x in ("ReferenceError", "TypeError", "is not a type", "Cannot assign", "Unable to assign", "is not defined", "Unexpected token", "Binding loop", "Invalid property assignment"))]
            self.assertFalse(fatal, "\n".join(fatal))
        finally:
            qInstallMessageHandler(previous_handler)



if __name__ == "__main__":
    unittest.main(verbosity=2)
