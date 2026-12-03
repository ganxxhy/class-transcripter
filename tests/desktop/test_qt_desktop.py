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
from time import monotonic
import unittest
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from estudio.presentation.desktop import sky, weather, appearance, profile, diagnostics, system_accent, desktop_integration, title_bar
from estudio.application import academics as academic_use_cases
from estudio.application import transcripts as transcript_model
from estudio.domain import academics as academic_model
from estudio.presentation.desktop.models import classes as classes_model
from estudio.presentation.desktop.models import dashboard as dashboard_model
from estudio.presentation.desktop.models import documents as documents_model
from estudio.presentation.desktop.models import statistics as statistics_model
from estudio.presentation.desktop.models import tasks as tasks_model
from estudio.application import summary_policy
from estudio.infrastructure.audio.meter import AudioBatcher
import tempfile
import numpy as np


def sample_config():
    return {"perfil": {"nombre": "Prueba", "estudios": ""}, "asignaturas": [{"id": "math", "nombre": "Matemáticas", "color": "#0E9F8E"}],
            "horario": [{"dia": "lunes", "inicio": "09:00", "fin": "10:00", "asignatura": "math", "aula": "Aula 1"}], "ajustes": {}}


def sample_records():
    return [{"id": "2026-11-23_090000_math", "asignatura": "math", "nombre_asignatura": "Matemáticas", "fecha": "2026-11-23", "duracion_s": 3600,
             "estado_resumen": "listo", "n_segmentos": 2, "en_curso": False,
             "resumen": {"titulo": "Álgebra", "resumen": "## Vectores\nContenido de prueba.", "destacados": [{"tipo": "entrega", "titulo": "Ejercicio", "fecha_iso": "2026-11-30"}, {"tipo": "examen", "titulo": "Parcial", "fecha_iso": "2026-12-01"}]}}]


def task_filter_dashboard():
    """Two subjects, three pending tasks, one completed task, two exams."""
    cfg = sample_config()
    cfg["asignaturas"].append({"id": "web", "nombre": "Desarrollo web", "color": "#2563EB"})
    records = sample_records()
    records[0]["resumen"]["destacados"].append({"tipo": "aviso", "titulo": "Leer documentación"})
    web_record = dict(copy.deepcopy(sample_records()[0]), id="web-record", asignatura="web")
    web_record["resumen"]["destacados"].append({"tipo": "aviso", "titulo": "Revisar API"})
    records.append(web_record)
    return dashboard_model.dashboard(cfg, records, {records[0]["id"] + "~0"}, datetime(2026, 11, 30, 12))


class DataTests(unittest.TestCase):
    def test_modal_surfaces_and_stable_loading_placeholders(self):
        base = ROOT / "src/estudio" / "presentation/desktop"
        for name in ("Main.qml", "Setup.qml"):
            qml = (base / name).read_text(encoding="utf-8")
            dialog = ((base / "widgets/JDialog.qml").read_text(encoding="utf-8") if name == "Main.qml" else qml.split("component JDialog : Dialog", 1)[1].split("    component ", 1)[0])
            self.assertIn("border.width: 0; SoftShadow {", dialog)
            self.assertIn("panel.themeWindow.modalDepth" if name == "Main.qml" else "win.modalDepth", dialog)
            self.assertIn("layer.effect: MultiEffect", qml)
            self.assertIn("GraphicsInfo.api !== GraphicsInfo.Software", qml)
        qml = (base / "Main.qml").read_text(encoding="utf-8")
        skeleton = (base / "controls/SkeletonBlock.qml").read_text(encoding="utf-8")
        self.assertIn("SequentialAnimation on pulse", skeleton)
        self.assertNotIn("SequentialAnimation on opacity", skeleton)
        self.assertIn('objectName: "startupSkeleton"', (base / "pages/InitialLoadingPage.qml").read_text(encoding="utf-8"))
        for name, resource in (("liveTranscriptSkeleton", "pages/RecordingPage.qml"),
                               ("detailLoadingSkeleton", "pages/LibraryPage.qml"),
                               ("storageSkeleton", "Main.qml"),
                               ("classSkeleton", "pages/LibraryPage.qml")):
            self.assertIn(f'objectName: "{name}"', (base / resource).read_text(encoding="utf-8"))

    def test_context_routes_and_local_save_indicators(self):
        qml = (ROOT / "src/estudio/presentation/desktop/Main.qml").read_text(encoding="utf-8")
        opening = qml.split("function openClass(id)", 1)[1].split("function backFromClass", 1)[0]
        self.assertIn('page === "Resúmenes" ? "Resúmenes" : "Clases"', opening)
        self.assertLess(opening.index("backend.openClass(id)"), opening.index("page = destination"))
        self.assertIn("detailOrigin = navigationSnapshot()", opening)
        self.assertIn("restoreNavigation(origin, false)", qml)
        self.assertIn("origin.taskFilters", qml)
        self.assertIn('objectName: "contextBackButton"', (ROOT / "src/estudio/presentation/desktop/widgets/PageTitle.qml").read_text(encoding="utf-8"))
        library = (ROOT / "src/estudio/presentation/desktop/pages/LibraryPage.qml").read_text(encoding="utf-8")
        self.assertIn('visible: library.showingDetail && !library.detailLoading', library)
        self.assertIn('visible: library.detailLoading', library)
        qml = (ROOT / "src/estudio/presentation/desktop/pages/SettingsPage.qml").read_text(encoding="utf-8")
        for category in ("profile", "capture", "provider", "hub"):
            self.assertIn(f'objectName: "{category}SaveNotice"; pending: prefs.{category}Dirty', qml)
        self.assertIn("pendingChanges: prefs.providerDirty || prefs.hubDirty", qml)
        notice = (ROOT / "src/estudio/presentation/desktop/widgets/SaveNotice.qml").read_text(encoding="utf-8")
        self.assertIn("Tienes cambios sin guardar", notice)
        self.assertIn('noticeIcon: pending ? "circle-alert" : "check"', notice)
        self.assertIn('tint: notice.noticeColor', notice)
        self.assertNotIn("notice.themeWindow.accent", notice)
        self.assertNotIn("notice.themeWindow.blue", notice)
        self.assertIn("pendingChanges ? card.themeWindow.blend(card.themeWindow.surface, card.themeWindow.warningColor", (ROOT / "src/estudio/presentation/desktop/widgets/Card.qml").read_text(encoding="utf-8"))
        self.assertTrue((ROOT / "src/estudio/presentation/desktop/icons/circle-alert.svg").is_file())
        self.assertIn('confirmation=message; confirmationTimer.restart()', notice)
        # Never clear a key when submitting a save that can still fail.
        provider_save = qml.split('objectName: "saveProviderButton"', 1)[1].split("\n", 1)[0]
        self.assertNotIn('apiKey.text=""', provider_save)

    def test_demo_profile_isolated_real_storage_and_varied_contents(self):
        import importlib.util
        from estudio.infrastructure.storage.storage_activation import active_database
        from estudio.infrastructure.storage.sqlite_store import SQLiteClassRepository
        spec = importlib.util.spec_from_file_location("seed_demo", ROOT / "tools" / "seed_demo.py")
        demo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(demo)
        today = date(2026, 12, 1)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "demo"
            demo.seed_profile(root, today)
            cfg = json.loads((root / "config.json").read_text(encoding="utf-8"))
            repo = SQLiteClassRepository(active_database(root / "datos"))
            records = repo.listar()
            dashboard = dashboard_model.dashboard(cfg, records, set(repo.leer_estado()["hechos"]), datetime(2026, 12, 1, 12))
            self.assertEqual(len(cfg["asignaturas"]), 8)
            self.assertGreater(len(records), 40)
            self.assertTrue(any(r["estado_resumen"] == "pendiente" for r in records))
            self.assertTrue(any(r["estado_resumen"] == "listo" for r in records))
            self.assertTrue(repo.leer_estado()["hechos"])
            self.assertTrue(any(x["type"] == "examen" for x in dashboard["pending"]))
            self.assertTrue(any(x["type"] == "entrega" for x in dashboard["pending"]))
            self.assertTrue(any(x["n_segmentos"] > 40 for x in records))
            self.assertFalse(cfg["ajustes"]["jornada_auto_summaries"])
            self.assertFalse(cfg["ajustes"]["jornada_auto_listen"])
            original = (root / "config.json").read_bytes()
            with self.assertRaises(FileExistsError):
                demo.seed_profile(root, today)
            self.assertEqual((root / "config.json").read_bytes(), original)
            self.assertEqual(demo.build_demo(today, 42, 1), demo.build_demo(today, 42, 1))

    def test_subject_overview_counts_next_slot_and_retains_all_classes(self):
        cfg = sample_config()
        cfg["asignaturas"].append({"id":"web", "nombre":"Desarrollo web", "color":"#2563EB"})
        cfg["horario"].append({"dia":"martes", "inicio":"08:00", "fin":"09:00", "asignatura":"web", "aula":""})
        records = [dict(copy.deepcopy(sample_records()[0]), id=f"2026-11-{n:02d}_090000_math") for n in range(1,13)]
        records.append(dict(copy.deepcopy(records[0]), id="2026-11-24_090000_orphan", asignatura="unknown"))
        completed = {records[0]["id"] + "~0"}
        model = dashboard_model.dashboard(cfg, records, completed, datetime(2026, 11, 23, 10, 15))
        math, web = model["subjects"]
        self.assertEqual(math["classCount"], 12)
        self.assertEqual(math["readyCount"], 12)
        self.assertEqual(math["duration"], "12 h 00 min")
        self.assertEqual(math["pendingCount"], 11)
        self.assertEqual(math["examCount"], 12)
        self.assertEqual(math["nextClass"]["date"], "2026-11-30")
        self.assertEqual(web["classCount"], 0)
        self.assertEqual(web["nextClass"]["dayText"], "Mañana")
        self.assertEqual(len(model["classes"]), 13)
        self.assertEqual(model["classes"][0]["subjectId"], "unknown")
        self.assertTrue(all("subjectId" in t for t in model["tasks"]))

    def test_task_groups_preserve_subject_identity_status_dates_and_all_items(self):
        cfg = sample_config()
        cfg["asignaturas"] += [{"id": "web", "nombre": "Desarrollo web", "color": "#2563EB"},
                              {"id": "empty", "nombre": "Sin contenidos", "color": "#475569"}]
        records = sample_records()
        records[0]["resumen"]["destacados"] += [
            {"tipo": "aviso", "titulo": "Sin fecha"},
            {"tipo": "trabajo", "titulo": "Anterior", "fecha_iso": "2026-11-29"},
            {"tipo": "entrega", "titulo": "Posterior", "fecha_iso": "2026-12-07"},
            {"tipo": "fecha", "titulo": "Fecha inválida", "fecha_iso": "no válida"},
        ]
        records.append(dict(copy.deepcopy(sample_records()[0]), id="web-record", asignatura="web"))
        records.append(dict(copy.deepcopy(sample_records()[0]), id="orphan-record", asignatura="unknown"))
        records.append(dict(copy.deepcopy(sample_records()[0]), id="unassigned-record", asignatura=""))
        completed = {records[0]["id"] + "~0"}
        model = dashboard_model.dashboard(cfg, records, completed, datetime(2026, 11, 30, 12))
        groups = {g["key"]: g for g in model["taskGroups"]}
        self.assertEqual(len(groups), 5)
        self.assertEqual(groups["subject:web"]["name"], "Desarrollo web")
        self.assertEqual(groups["subject:"]["name"], "Sin asignatura")
        self.assertEqual(groups["subject:empty"]["tasks"], [])
        self.assertEqual(groups["subject:empty"]["exams"], [])
        math = groups["subject:math"]
        self.assertEqual(len(math["tasks"]), 5)
        self.assertEqual(len(math["exams"]), 1)
        by_title = {t["title"]: t for t in math["tasks"] + math["exams"]}
        self.assertTrue(by_title["Ejercicio"]["done"])
        for title, bucket in (("Ejercicio", "today"), ("Parcial", "week"), ("Anterior", "past"),
                              ("Posterior", "later"), ("Sin fecha", "undated"), ("Fecha inválida", "undated")):
            self.assertEqual(by_title[title]["dateBucket"], bucket)
        keys = [t["key"] for g in groups.values() for t in g["tasks"] + g["exams"]]
        self.assertCountEqual(keys, [t["key"] for t in model["tasks"]])
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(t["type"] != "examen" for g in groups.values() for t in g["tasks"]))
        self.assertTrue(all(t["type"] == "examen" for g in groups.values() for t in g["exams"]))
        self.assertEqual(tasks_model.task_date_bucket("2026-12-06", date(2026, 11, 30)), "week")
        self.assertEqual(tasks_model.task_date_bucket("2026-12-07", date(2026, 11, 30)), "later")

    def test_task_filter_dashboard_fixture_has_expected_pending_and_completed_items(self):
        groups = {g["key"]: g for g in task_filter_dashboard()["taskGroups"]}
        math, web = groups["subject:math"], groups["subject:web"]
        self.assertEqual([(t["title"], t["dateBucket"]) for t in math["tasks"] if not t["done"]],
                         [("Leer documentación", "undated")])
        self.assertEqual([(t["title"], t["dateBucket"]) for t in math["tasks"] if t["done"]],
                         [("Ejercicio", "today")])
        self.assertCountEqual([(t["title"], t["dateBucket"]) for t in web["tasks"] if not t["done"]],
                              [("Ejercicio", "today"), ("Revisar API", "undated")])
        self.assertFalse(any(t["done"] for t in web["tasks"]))
        self.assertEqual([(t["done"], t["dateBucket"]) for g in (math, web) for t in g["exams"]],
                         [(False, "week"), (False, "week")])

    def test_task_page_shares_filters_without_subject_management(self):
        page = (ROOT / "src/estudio/presentation/desktop/pages/TasksPage.qml").read_text(encoding="utf-8")
        for name in ("taskSubjectPicker", "taskStatusPicker", "taskDatePicker", "taskSubjectGroups", "taskEmptyState"):
            self.assertIn('objectName: "' + name + '"', page)
        self.assertIn("model: taskRoot.visibleGroups", page)
        self.assertRegex(page, r"Widgets\.TaskRow \{[^\n]*item: modelData; showSubject: false")
        self.assertIn("onExamsChanged: resetFilters()", page)
        self.assertNotIn("subjectDialogFor", page)
        self.assertNotIn("removeSubject", page)
        self.assertNotIn("Eliminar asignatura", page)

    def test_celestial_position_has_no_screen_coordinate_animation(self):
        source = (ROOT / "src/estudio/presentation/desktop/SkyScene.qml").read_text(encoding="utf-8")
        orb = source.split("id: orb", 1)[1].split("id: disc", 1)[0]
        self.assertNotIn("Behavior on x", orb)
        self.assertNotIn("Behavior on y", orb)
        self.assertIn("position.x === undefined", orb)
        self.assertIn("position.y === undefined", orb)
        instant = datetime(2026, 11, 23, 0, 40, tzinfo=timezone.utc)
        a = sky.celestial_state(instant, 41.65, -.88)
        b = sky.celestial_state(instant + timedelta(seconds=8), 41.65, -.88)
        for name in ("sun", "moon"):
            self.assertLess(abs(a[name]["x"]-b[name]["x"]), .002)
            self.assertLess(abs(a[name]["y"]-b[name]["y"]), .002)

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
        path = ROOT / 'src/estudio' / 'presentation/desktop'
        prefs = (path / 'SkyPreferences.qml').read_text(encoding='utf-8')
        setup = (path / 'Setup.qml').read_text(encoding='utf-8')
        scene = (path / 'SkyScene.qml').read_text(encoding='utf-8')
        self.assertIn('component Toggle : Switch', prefs)
        self.assertIn('property bool advancedOpen: false', prefs)
        self.assertIn('visible: options.advancedOpen', prefs)
        self.assertLess(prefs.index('objectName: "skyAdvancedOptions"'), prefs.index('objectName: "cardOpacitySlider"'))
        self.assertLess(prefs.index('objectName: "skyAdvancedOptions"'), prefs.index('objectName: "weatherRealOption"'))
        self.assertNotIn('protectedLeft', setup + scene)
        appearance_page = (path / 'setup_pages/AppearancePage.qml').read_text(encoding='utf-8')
        self.assertIn('fullBackgroundPreview: true', appearance_page)
        self.assertIn('pageLoader.item.weatherPreview', setup)
        self.assertIn('property alias weatherPreview: setupSkyOptions.previewWeather', appearance_page)

    def test_dropdowns_share_vector_chevron_and_advanced_section_is_disclosure(self):
        path = ROOT / 'src/estudio' / 'presentation/desktop'
        for file in ('Main.qml', 'Setup.qml', 'SkyPreferences.qml'):
            source = (path / file).read_text(encoding='utf-8')
            if file != 'SkyPreferences.qml':
                source += (path / 'controls/JCombo.qml').read_text(encoding='utf-8')
            self.assertRegex(source, r'indicator: (?:Desktop\.)?Chevron \{')
            self.assertNotRegex(source, r'indicator: Text\s*\{[^}]*[⌄⌃▼▾]')
        arrow = (path / 'Chevron.qml').read_text(encoding='utf-8')
        self.assertIn('onStrokeColorChanged: requestPaint()', arrow)
        self.assertIn('rotation: expanded ? 180 : 0', arrow)
        prefs = (path / 'SkyPreferences.qml').read_text(encoding='utf-8')
        self.assertIn('objectName: "skyAdvancedSection"', prefs)
        self.assertIn('onClicked: options.advancedOpen = !options.advancedOpen', prefs)
        self.assertIn('expanded: options.advancedOpen', prefs)
        self.assertNotIn('checkable: true', prefs)

    def test_filled_selectors_and_advanced_sections_keep_text_input_outlines(self):
        path = ROOT / "src/estudio" / "presentation/desktop"
        for file in ("Main.qml", "Setup.qml"):
            source = (path / file).read_text(encoding="utf-8")
            self.assertIn("component JCombo : Shared.JCombo { themeWindow: win }", source)
            self.assertIn("component JField : Shared.JField { themeWindow: win }", source)
            combo = (path / "controls/JCombo.qml").read_text(encoding="utf-8")
            self.assertIn("border.width: combo.visualFocus ? 2 : 0", combo)
            self.assertIn("combo.themeWindow.hoverColor", combo)
            self.assertIn("color: combo.themeWindow.theme.menu; border.width: 0", combo)
            field = (path / "controls/JField.qml").read_text(encoding="utf-8")
            self.assertIn("border.width: field.activeFocus ? 2 : 1", field)
        main = (path / "Main.qml").read_text(encoding="utf-8")
        advanced = (path / "widgets/AdvancedOptions.qml").read_text(encoding="utf-8")
        self.assertIn("color: advanced.themeWindow.disclosureColor; border.width: 0", advanced)
        prefs = (path / "SkyPreferences.qml").read_text(encoding="utf-8")
        self.assertIn("border.width: picker.visualFocus ? 2 : 0", prefs)
        self.assertIn("color: options.colors.menu; border.width: 0", prefs)
        section = prefs.split("id: advancedSection", 1)[1].split("ColumnLayout {", 1)[0]
        self.assertIn("border.width: 0", section)

    def test_dropdown_popup_has_contrasting_surface_and_only_outer_row_corners(self):
        path = ROOT / "src/estudio" / "presentation/desktop"
        for file, control, palette_ref in (("controls/JCombo.qml", "combo", "combo.themeWindow.theme"),
                                           ("SkyPreferences.qml", "picker", "options.colors")):
            source = (path / file).read_text(encoding="utf-8")
            self.assertIn("topLeftRadius: option.index === 0 ? 9 : 0", source)
            self.assertIn("topRightRadius: topLeftRadius", source)
            self.assertIn(f"bottomLeftRadius: option.index === {control}.count - 1 ? 9 : 0", source)
            self.assertIn("bottomRightRadius: bottomLeftRadius", source)
            self.assertIn(f"{palette_ref}.menuSelected", source)
            self.assertIn(f"{palette_ref}.menuHover", source)
        for mode in ("light", "dark"):
            p = appearance.palette({"theme": mode, "accent": "solar"}, False, None, {})
            self.assertGreater(appearance.contrast(p["menu"], p["surface"]), 1.25)
            self.assertGreater(appearance.contrast(p["menu"], p["paper"]), 1.2)
            self.assertEqual(len({p[key] for key in ("menu", "menuSelected", "menuHover")}), 3)
            for fill in ("menu", "menuSelected", "menuHover"):
                for ink in ("ink", "muted"):
                    self.assertGreaterEqual(appearance.contrast(p[fill], p[ink]), 4.5, (mode, fill, ink))

    def test_shared_interaction_palette_has_clear_hierarchy_and_safe_ink(self):
        fills = ("secondary", "secondaryHover", "secondaryPressed", "disclosure",
                 "control", "controlHover", "controlPressed", "disabled")
        for mode in ("light", "dark"):
            for accent in ("#000000", "#FFFFFF", "#2563EB", "#88A8FF", "#F69A66", "#777777", "#00FF00"):
                p = appearance.palette({"theme": mode, "accent": "system"}, False, accent, {})
                for fill in fills:
                    for ink in ("ink", "muted", "danger", "controlAccentInk"):
                        self.assertGreaterEqual(appearance.contrast(p[fill], p[ink]), 4.5, (mode, accent, fill, ink))
                self.assertGreaterEqual(appearance.contrast(p["selectedInk"], p["selected"]), 4.5)
                for role in ("secondary", "disclosure"):
                    self.assertGreater(appearance.contrast(p[role], p["surface"]),
                                       appearance.contrast(p["paper"], p["surface"]))
                for states in (("secondary", "secondaryHover", "secondaryPressed"),
                               ("control", "controlHover", "controlPressed")):
                    self.assertEqual(len({p[key] for key in states}), 3)
                    ratios = [appearance.contrast(p["surface"], p[key]) for key in states]
                    self.assertEqual(ratios, sorted(ratios))

    def test_home_quick_actions_use_distinct_fills_and_safe_ink(self):
        roles = ("quickAction", "quickActionHover", "quickActionPressed")
        for mode in ("light", "dark"):
            for accent in ("#000000", "#FFFFFF", "#2563EB", "#88A8FF", "#F69A66", "#777777", "#00FF00"):
                p = appearance.palette({"theme": mode, "accent": "system", "cardOpacity": 87}, False, accent, {})
                ratios = [appearance.contrast(p[role], p["surface"]) for role in roles]
                self.assertEqual(ratios, sorted(ratios))
                self.assertEqual(len(set(ratios)), 3)
                self.assertGreater(ratios[0], appearance.contrast(p["secondary"], p["surface"]))
                for role in roles:
                    for ink in ("ink", "controlAccentInk"):
                        self.assertGreaterEqual(appearance.contrast(p[role], p[ink]), 4.5, (mode, role, ink))
        qml = (ROOT / "src/estudio/presentation/desktop/pages/HomePage.qml").read_text(encoding="utf-8")
        actions = qml.split('objectName: "homeQuickActions"', 1)[1].split('    Widgets.Card {', 1)[0]
        self.assertEqual(actions.count("quickAction: true"), 4)
        self.assertIn("columns: homeOverview.wide ? 4 : 2", actions)
        button = (ROOT / "src/estudio/presentation/desktop/widgets/JButton.qml").read_text(encoding="utf-8")
        self.assertIn("quickAction ? (down ? action.themeWindow.theme.quickActionPressed : hovered ? action.themeWindow.theme.quickActionHover : action.themeWindow.theme.quickAction)", button)

    def test_icon_raster_size_independent_and_github_solid(self):
        path = ROOT / "src/estudio" / "presentation/desktop"
        for name in ("Main.qml", "Setup.qml"):
            qml = (path / name).read_text(encoding="utf-8")
            self.assertIn("component JIcon : Shared.JIcon { themeWindow: win }", qml)
            icon = (path / "controls/JIcon.qml").read_text(encoding="utf-8")
            self.assertIn("sourceSize: Qt.size(rasterSize, rasterSize)", icon)
            self.assertNotIn("sourceSize.height: sourceSize.width", icon)
        asset = (path / "icons" / "github.svg").read_text(encoding="utf-8")
        self.assertIn('fill="#2563EB"', asset)
        self.assertNotIn('fill="none"', asset)

    def test_interaction_visibility_at_ninety_percent_card_opacity(self):
        for mode, roles in (("dark", ("control", "secondary")), ("light", ("disclosure",))):
            p = appearance.palette({"theme": mode, "accent": "solar", "cardOpacity": 90}, False, None, {})
            for endpoint in (0, 255):
                bg = appearance._hex(tuple(x * .9 + endpoint * .1 for x in appearance._rgb(p["surface"])))
                for role in roles:
                    self.assertGreaterEqual(appearance.contrast(p[role], bg), 1.18, (mode, role, bg))

    def test_interaction_styles_share_tokens_and_statistics_cards_fill_row(self):
        path = ROOT / "src/estudio" / "presentation/desktop"
        for name in ("Main.qml", "Setup.qml"):
            qml = (path / name).read_text(encoding="utf-8")
            button = (path / ("widgets" if name == "Main.qml" else "setup_widgets") / "JButton.qml").read_text(encoding="utf-8")
            context = "action.themeWindow"
            self.assertIn('symbol === "github" ? 22 : 16', button)
            self.assertIn('Layout.preferredWidth: action.symbolSize; Layout.preferredHeight: action.symbolSize', button)
            self.assertIn(f'down ? {context}.secondaryPressed : hovered ? {context}.secondaryHover', button)
            disclosure = (path / ('widgets' if name == 'Main.qml' else 'setup_widgets') / 'AdvancedOptions.qml').read_text(encoding='utf-8')
            self.assertIn('color: advanced.themeWindow.disclosureColor; border.width: 0', disclosure)
            self.assertIn('combo.hovered ? combo.themeWindow.hoverColor : combo.themeWindow.controlColor',
                          (path / 'controls/JCombo.qml').read_text(encoding='utf-8'))
        main = (path / "pages/StatisticsPage.qml").read_text(encoding="utf-8")
        for name in ("statsCalendarCard", "statsInsightsCard"):
            card = main.split('objectName: "'+name+'"', 1)[1].split('Section {', 1)[0]
            self.assertIn('Layout.fillHeight: true', card)
        shared = (path / "SkyPreferences.qml").read_text(encoding="utf-8")
        self.assertIn('color: options.colors.disclosure', shared)
        self.assertIn('options.colors.controlPressed', shared)
        panel = (path / "ActivityPanel.qml").read_text(encoding="utf-8")
        self.assertIn('panel.paletteData.secondaryHover', panel)
        self.assertIn('panel.paletteData.secondaryPressed', panel)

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

    def test_card_opacity_changes_over_a_meaningful_contrast_safe_range(self):
        for mode in ('light', 'dark'):
            base = {'theme': mode, 'accent': 'solar'}
            lower = appearance.palette({**base, 'cardOpacity': 75}, False, None, {'altitude': 0})
            upper = appearance.palette({**base, 'cardOpacity': 100}, False, None, {'altitude': 0})
            self.assertEqual(lower['cardOpacity'], 75)
            self.assertEqual(upper['cardOpacity'], 100)
        root = ROOT / 'src/estudio' / 'presentation/desktop'
        shared = (root / 'SkyPreferences.qml').read_text(encoding='utf-8')
        self.assertIn('options.previewOpacity', shared)
        self.assertIn('spacing: options.previewSpacing', shared)
        self.assertIn('onMoved: { options.draftOpacity = Math.round(value)', shared)
        for file in ('Main.qml', 'Setup.qml'):
            source = (root / file).read_text(encoding='utf-8')
            self.assertIn('cardPreview.previewOpacity', source)
            self.assertIn('cardPreview.previewSpacing', source)
            self.assertIn('ThemeTransition {', source)
        transition = (root / 'ThemeTransition.qml').read_text(encoding='utf-8')
        self.assertIn('scene.grabToImage(function(result)', transition)
        self.assertIn('previousFrame.source = result.url', transition)
        self.assertIn('previousFrame.opacity = 1', transition)
        self.assertIn('duration: 650', transition)
        self.assertNotIn('id: veil', transition)
        self.assertIn('scene: mainScene', (root / 'Main.qml').read_text(encoding='utf-8'))
        self.assertIn('scene: setupScene', (root / 'Setup.qml').read_text(encoding='utf-8'))
        self.assertIn('if (!motion)', transition)
        self.assertIn('enabled: false', transition)
        workflow = (ROOT / '.github' / 'workflows' / 'compilar.yml').read_text(encoding='utf-8')
        for separator in (';', ':'):
            self.assertIn(f'ThemeTransition.qml{separator}estudio/presentation/desktop', workflow)

    def test_model_preparation_has_stationary_dots_and_rectangular_accent_progress(self):
        source = (ROOT / 'src/estudio' / 'presentation/desktop' / 'pages/RecordingPage.qml').read_text(encoding='utf-8')
        loading = source.split('id: preparationRow', 1)[1].split('text: "Reintentar carga del modelo"', 1)[0]
        spinner, progress = loading.split('id: modelProgress', 1)
        self.assertIn('objectName: "modelPreparationSpinner"', spinner)
        self.assertIn('visible: recordingRoot.windowContext.modelPreparation.phase === "downloading"', spinner)
        self.assertIn('Layout.preferredWidth: 30; Layout.preferredHeight: 30', spinner)
        self.assertIn('model: 12', spinner)
        self.assertIn('width: 4.5; height: width; radius: width / 2', spinner)
        self.assertIn('11.5 * Math.cos(angle)', spinner)
        self.assertIn('11.5 * Math.sin(angle)', spinner)
        self.assertIn('age: (preparationSpinner.phase - index + 12) % 12', spinner)
        self.assertIn('Behavior on opacity', spinner)
        self.assertIn('onTriggered: preparationSpinner.phase = (preparationSpinner.phase + 1) % 12', spinner)
        self.assertNotIn('rotation', spinner)
        self.assertIn('font.pixelSize: 18', spinner)
        self.assertIn('Layout.alignment: Qt.AlignVCenter', spinner)
        self.assertIn('objectName: "modelPreparationProgress"', progress)
        self.assertIn('modelProgress.visualPosition', progress)
        self.assertIn('indeterminate: recordingRoot.windowContext.modelPreparation.phase !== "downloading" || typeof recordingRoot.windowContext.modelPreparation.percent !== "number"', progress)
        self.assertNotIn('radius:', progress)
        self.assertIn('objectName: "modelPreparationGaps"', progress)
        self.assertIn('model: 3', progress)
        self.assertIn('color: recordingRoot.windowContext.line', progress)
        self.assertIn('progressGaps.travel - index * 0.12', progress)
        self.assertIn('t + 0.12 * Math.sin(2 * Math.PI * t)', progress)
        self.assertIn('progressGaps.motion ?', progress)
        self.assertIn('visible: !modelProgress.indeterminate', progress)
        self.assertGreaterEqual(loading.count('color: recordingRoot.windowContext.accent'), 3)
        self.assertNotIn('BusyIndicator', loading)

    def test_real_weather_option_is_visibly_disabled_in_shared_preferences(self):
        path = ROOT / 'src/estudio' / 'presentation/desktop'
        source = (path / 'SkyPreferences.qml').read_text(encoding='utf-8')
        self.assertRegex(source, r'objectName: "weatherRealOption"; text: "Meteorología real · En desarrollo"\s+enabled: false; checked: false')
        for file in ('Main.qml', 'Setup.qml'):
            qml = (path / file).read_text(encoding='utf-8')
            preferences = (path / ('pages/SettingsPage.qml' if file == 'Main.qml' else 'setup_pages/AppearancePage.qml')).read_text(encoding='utf-8')
            self.assertIn('SkyPreferences {', preferences)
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
            self.assertFalse(registration.supported)
            with self.assertRaises(RuntimeError):
                registration.set(True)
            self.assertFalse(registration.path.exists())
            registration = desktop_integration.LoginRegistration(script, root / "test data", platform="linux", config_home=root, allow_isolated=True)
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
        self.assertFalse(dashboard_model.dashboard(cfg, [], set())["autoSummaries"])
        summary_policy.set_automatic_summaries(cfg, True)
        self.assertTrue(summary_policy.may_schedule(cfg, provider))
        self.assertFalse(summary_policy.may_schedule(cfg, lambda _: False))
        self.assertTrue(dashboard_model.dashboard(cfg, [], set())["autoSummaries"])
        summary_policy.set_automatic_summaries(cfg, False)
        self.assertFalse(summary_policy.may_schedule(cfg, provider))

    def test_auto_summary_recovery_does_not_dispatch_and_respects_job_lock(self):
        from estudio.infrastructure.storage.sqlite_store import SQLiteClassRepository
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as folder:
            repo = Mock()
            repo.summary_lock = SQLiteClassRepository(Path(folder) / "classes.sqlite3").summary_lock
            repo.clases_abiertas_huerfanas.return_value = ["orphan"]
            repo.listar.return_value = [{"id": "pending", "estado_resumen": "pendiente"},
                                        {"id": "abandoned", "estado_resumen": "generando"},
                                        {"id": "running", "estado_resumen": "en_cola"}]
            repo.leer.return_value = {"estado_resumen": "generando"}
            # Use a valid persisted class ID for the repository lock.
            with repo.summary_lock("running") as owned:
                self.assertTrue(owned)
                summary_policy.recover_recordings(repo, Mock())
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
        button = (ROOT / "src/estudio/presentation/desktop/widgets/JButton.qml").read_text(encoding="utf-8")
        self.assertIn("primary ? action.themeWindow.accentForeground", button)
        self.assertIn("down ? action.themeWindow.accentPressed : hovered ? action.themeWindow.accentHover", button)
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
            return dashboard_model.dashboard(cfg, [], set(), now)["nextClass"]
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
        self.assertEqual(classes_model.class_state(record, cid)["status"], "En curso")
        closing = classes_model.class_state(record, "other-class")
        self.assertEqual(closing["status"], "Transcribiendo")
        self.assertTrue(closing["processing"])
        self.assertFalse(closing["summaryProcessing"])
        record.update(en_curso=False, estado_resumen="en_cola")
        self.assertEqual(classes_model.class_state(record, "")["status"], "En cola")
        record["estado_resumen"] = "generando"
        self.assertTrue(classes_model.class_state(record, "")["summaryProcessing"])
        self.assertEqual(classes_model.class_state(record, "")["status"], "Resumiendo")
        record["estado_resumen"] = "listo"
        self.assertTrue(classes_model.class_state(record, "")["ready"])
        record["estado_resumen"] = "error"
        self.assertEqual(classes_model.class_state(record, "")["status"], "Error")

    def test_transcript_segments_are_plain_text_with_real_timestamps(self):
        record = {"segmentos": [{"ini": 3665.9, "texto": "<html>literal</html>"}]}
        self.assertEqual(transcript_model.transcription_segments(record), [{"time": "01:01:05", "text": "<html>literal</html>"}])
        html = documents_model.printable_html("## Tema\n**Concepto** <img src='file:///secret'>")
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
            with Image.open(ROOT / "src/estudio" / "presentation/desktop" / "assets" / f"card-shadow-{theme}.png") as im:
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

    def test_statistics_daily_window_matches_subject_totals(self):
        cfg = sample_config()
        cfg["asignaturas"].append({"id": "web", "nombre": "Desarrollo web", "color": "#2563EB"})
        template = sample_records()[0]
        entries = [("2026-11-03", "math", 3600), ("2026-11-04", "math", 5400),
                   ("2026-11-30", "web", 7200), ("2026-11-30", "web", 1800),
                   ("2026-11-30", "unknown", 600), ("2026-11-30", "", 300),
                   ("2026-11-02", "math", 10000), ("2026-12-01", "math", 10000)]
        records = [dict(copy.deepcopy(template), id=f"stats-{i}", fecha=day, asignatura=sid, duracion_s=seconds)
                   for i, (day, sid, seconds) in enumerate(entries)]
        model = dashboard_model.dashboard(cfg, records, set(), datetime(2026, 11, 30, 12))
        days = model["dailyStats"]
        self.assertEqual(len(days), 28)
        self.assertEqual((days[0]["date"], days[-1]["date"]), ("2026-11-03", "2026-11-30"))
        self.assertEqual(days[2]["seconds"], 0)
        self.assertEqual(days[-1]["seconds"], 9900)
        self.assertEqual(sum(d["seconds"] for d in days), 18900)
        self.assertEqual(sum(g["seconds"] for g in model["subjectStats"]), 18900)
        self.assertEqual({g["id"]: g["seconds"] for g in model["subjectStats"]},
                         {"math": 9000, "web": 9000, "unknown": 600, "": 300})
        self.assertEqual(model["plannedWeekSeconds"], 3600)
        self.assertEqual(len(model["stats"]), 7)
        self.assertEqual(statistics_model.daily_statistics([], date(2026, 11, 30))[1], [])

    def test_statistics_range_preference_is_independent_and_validated(self):
        cfg = sample_config()
        self.assertEqual(statistics_model.statistics_range(cfg), "28d")
        appearance.save_preferences(cfg, "dark", "solar")
        cfg["ajustes"]["jornada_statistics_view"] = "weekly"
        statistics_model.save_statistics_range(cfg, "90d")
        self.assertNotIn("jornada_statistics_view", cfg["ajustes"])
        self.assertEqual(dashboard_model.dashboard(cfg, [], set())["statisticsRange"], "90d")
        self.assertEqual(appearance.preferences(cfg)["theme"], "dark")
        with self.assertRaises(ValueError):
            statistics_model.save_statistics_range(cfg, "invalid")
        self.assertEqual(statistics_model.statistics_range(cfg), "90d")
        cfg["ajustes"]["jornada_statistics_range"] = "invalid"
        self.assertEqual(statistics_model.statistics_range(cfg), "28d")

    def test_statistics_ranges_share_totals_and_keep_calendar_boundaries(self):
        rows = [dict(date=day, subjectId=sid, subject=sid, color="#123456", seconds=secs, ready=True)
                for day,sid,secs in [("2026-11-30","a",3600),("2026-11-24","b",1800),
                                      ("2026-11-23","a",7200),("2026-11-03","b",600),
                                      ("2026-09-02","a",900),("2026-06-01","b",60),
                                      ("2026-12-01","b",1000),("","a",900)]]
        for period,total,grain in [("7d",5400,"day"),("28d",13200,"week"),("90d",14100,"week"),("all",14160,"month")]:
            view=statistics_model.statistics_overview(rows,date(2026,11,30),period)
            self.assertEqual(view["totalSeconds"], total)
            self.assertEqual(sum(b["seconds"] for b in view["buckets"]), total)
            self.assertEqual(sum(g["seconds"] for g in view["subjects"]), total)
            self.assertEqual(sum(g["classes"] for g in view["subjects"]), view["classCount"])
            self.assertAlmostEqual(sum(g["percent"] for g in view["subjects"]),100)
            self.assertEqual(view["grain"],grain)
            self.assertEqual(view["weekDuration"],"1 h 00 min")
            self.assertEqual(view["monthDuration"],"3 h 40 min")
            self.assertEqual(view["missingDateCount"],2)
        view=statistics_model.statistics_overview(rows,date(2026,11,30),"7d")
        self.assertEqual(view["previousDuration"],"2 h 00 min")
        self.assertEqual(view["previousPercent"],-25)
        self.assertEqual(view["bestDay"],"30/11/2026")
        empty=statistics_model.statistics_overview([],date(2026,11,30),"all")
        self.assertEqual(empty["totalSeconds"],0)
        self.assertEqual(empty["subjects"],[])
        self.assertIsNone(empty["previousPercent"])
        older=dict(rows[0],date="2022-01-01")
        annual=statistics_model.statistics_overview(rows+[older],date(2026,11,30),"all")
        self.assertEqual(annual["grain"],"year")
        self.assertEqual(len(annual["buckets"]),5)

    def test_statistics_single_page_and_compact_unblurred_status_bar(self):
        source = (ROOT / "src/estudio/presentation/desktop/Main.qml").read_text(encoding="utf-8")
        stats = (ROOT / "src/estudio/presentation/desktop/pages/StatisticsPage.qml").read_text(encoding="utf-8")
        self.assertIn('statsRoot.pageBackend.setStatisticsRange(modelData.value)', stats)
        self.assertIn('property var days: statsRoot.overview.buckets', stats)
        self.assertIn('model: statsRoot.overview.subjects', stats)
        self.assertNotIn('Vista semanal', stats)
        footer = source.split('id: activityBar', 1)[1].split('id: mainScene', 1)[0]
        self.assertIn('implicitHeight: 28', footer)
        self.assertNotIn('layer.effect', footer)
        dialog = (ROOT / 'src/estudio/presentation/desktop/widgets/JDialog.qml').read_text(encoding='utf-8')
        self.assertIn('parent.height-panel.statusBarHeight',dialog)
        self.assertIn('statusBarHeight: activityBar.height',source)
        self.assertIn('blurMax: 28; blur: .82',source)
        self.assertIn('layer.smooth: true',source)
        self.assertIn('#99152237',dialog)
        self.assertIn('c.createLinearGradient',stats)
        self.assertIn('c.lineTo(d.px(k),d.py(days[k].seconds))',stats)
        self.assertNotIn('var barWidth',stats)

    def test_dashboard_uses_real_input(self):
        model = dashboard_model.dashboard(sample_config(), sample_records(), {"2026-11-23_090000_math~0"}, datetime(2026, 11, 23, 9, 15))
        self.assertEqual(model["current"]["subject"], "Matemáticas")
        self.assertEqual(model["today"][0]["status"], "En curso")
        self.assertEqual(model["readyCount"], 1)
        self.assertEqual(model["stats"][-1]["seconds"], 3600)
        self.assertEqual([x["title"] for x in model["pending"]], ["Parcial"])
        self.assertEqual(model["name"], "Prueba")

    def test_empty_dashboard(self):
        model = dashboard_model.dashboard({"asignaturas": [], "horario": [], "perfil": {}}, [], set(), datetime(2026, 11, 29, 18))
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
            academic_model.save_slot(cfg, -1, "lunes", "09:30", "10:30", "math", "")
        with self.assertRaises(ValueError):
            academic_model.save_slot(cfg, -1, "lunes", "11:00", "10:30", "math", "")
        with self.assertRaises(ValueError):
            academic_model.save_slot(cfg, -1, "lunes", "11:00", "12:00", "missing", "")
        with self.assertRaises(ValueError):
            academic_model.save_slot(cfg, -1, "lunes", "25:00", "26:00", "math", "")
        academic_model.save_slot(cfg, -1, "miércoles", "09:00", "10:00", "math", "")
        self.assertEqual(cfg["horario"][1]["dia"], "miercoles")
        academic_model.save_slot(cfg, 0, "lunes", "10:00", "11:00", "math", "B")
        self.assertEqual(cfg["horario"][0]["inicio"], "10:00")

    def test_edit_preserves_subject_id_and_references(self):
        cfg = sample_config()
        academic_model.add_subject(cfg, "Álgebra", "#2563EB", "math")
        self.assertEqual(cfg["asignaturas"][0]["id"], "math")
        self.assertEqual(cfg["horario"][0]["asignatura"], "math")
        with self.assertRaises(ValueError):
            academic_model.add_subject(cfg, "algebra", "#2563EB")
        with self.assertRaises(ValueError):
            academic_model.remove_subject(cfg, "math", [])
        cfg["horario"] = []
        with self.assertRaises(ValueError):
            academic_model.remove_subject(cfg, "math", sample_records())
        academic_model.remove_subject(cfg, "math", [])
        self.assertEqual(cfg["asignaturas"], [])

    def test_import_atomic_and_idempotent(self):
        cfg = sample_config()
        payload = {"asignaturas": [{"id": "m", "nombre": "Matematicas"}, {"id": "p", "nombre": "Programación"}], "horario": [
            {"dia": "lunes", "inicio": "09:00", "fin": "10:00", "asignatura": "m"},
            {"dia": "martes", "inicio": "08:00", "fin": "09:00", "asignatura": "p"}]}
        self.assertEqual(academic_use_cases.import_schedule(cfg, json.dumps(payload)), 1)
        self.assertEqual(cfg["asignaturas"][0]["id"], "math")
        self.assertEqual(academic_use_cases.import_schedule(cfg, json.dumps(payload)), 0)
        original = copy.deepcopy(cfg)
        payload["horario"].append({"dia": "martes", "inicio": "08:30", "fin": "09:30", "asignatura": "m"})
        with self.assertRaises(ValueError):
            academic_use_cases.import_schedule(cfg, json.dumps(payload))
        self.assertEqual(cfg, original)

    def test_document_escapes_markup_and_formats_transcription(self):
        record = sample_records()[0]
        record["segmentos"] = [{"ini": 65, "texto": "Texto real"}]
        self.assertIn("## Vectores", documents_model.class_document(record))
        self.assertEqual(documents_model.transcription_text(record), "[01:05]  Texto real")
        html = documents_model.printable_html("# Título\n<img src='file:///secret'>\n## Apartado\n- dato")
        self.assertIn("<h1>Título</h1>", html)
        self.assertNotIn("<img", html)
        self.assertIn("&lt;img", html)

    def test_summary_cards_use_stored_sections_without_changing_full_export(self):
        record = sample_records()[0]
        record["resumen"].update(
            resumen="## Puntos clave\nA heading inside the original summary.\n<img src='file:///secret'>",
            puntos_clave=["Key point"], conceptos=[{"termino": "Vector", "explicacion": "Direction"}],
            tareas=["Homework"], destacados=[{"titulo": "Exam", "fecha_iso": "2026-12-01", "detalle": "Chapter 1"}])
        original = copy.deepcopy(record)
        blocks = documents_model.summary_sections(record)
        self.assertEqual([b["key"] for b in blocks], ["summary", "keyPoints", "concepts", "tasks", "highlights"])
        self.assertIn("A heading inside the original summary.", blocks[0]["html"])
        self.assertIn("&lt;img", blocks[0]["html"])
        self.assertNotIn("<img", blocks[0]["html"])
        self.assertIn("<b>Vector</b>", blocks[2]["html"])
        self.assertIn("2026-12-01", blocks[4]["html"])
        expected = ("# Álgebra\n\nMatemáticas · 2026-11-23\n\n"
                    "## Puntos clave\nA heading inside the original summary.\n<img src='file:///secret'>\n\n"
                    "## Puntos clave\n\n- Key point\n\n## Conceptos\n\n- **Vector**: Direction\n\n"
                    "## Tareas\n\n- Homework\n\n## Destacados\n\n- Exam · 2026-12-01 — Chapter 1")
        self.assertEqual(documents_model.class_document(record), expected)
        self.assertEqual(record, original)
        self.assertEqual(documents_model.summary_sections({}), [])
        self.assertEqual([b["key"] for b in documents_model.summary_sections({"resumen": {"resumen": "Text", "tareas": []}})], ["summary"])

    def test_summary_layout_uses_independent_cards_and_shared_wheel_policy(self):
        root = ROOT / "src/estudio/presentation/desktop"
        qml = (root / "pages/LibraryPage.qml").read_text(encoding="utf-8")
        layout = qml.split("id: summaryGrid", 1)[1]
        self.assertIn("detail.summarySections", layout)
        self.assertIn('objectName: "summaryCard-"+modelData.key', layout)
        self.assertIn("columns: width >= 900 ? 2 : 1", layout)
        self.assertIn("!classDetailCard.summaryBusy", layout)
        self.assertIn("readOnly: true; selectByMouse: true", layout)
        handlers = []
        for name in ("Main.qml", "Setup.qml"):
            source = (root / name).read_text(encoding="utf-8")
            handler = source.split("WheelHandler {", 1)[1].split("event.accepted = true", 1)[0]
            self.assertIn("acceptedDevices: PointerDevice.Mouse", handler)
            self.assertIn("event.pixelDelta.y || event.angleDelta.y * 90 / 120", handler)
            self.assertIn("Math.max(0, Math.min(scroll.contentHeight-scroll.height", handler)
            if name == "Main.qml":
                self.assertIn("!win.liveScrollHovered", handler)
            handlers.append(handler.replace(" && !win.liveScrollHovered", ""))
        self.assertEqual(*handlers)

    def test_summary_subject_filter_is_not_a_management_panel(self):
        qml = (ROOT / "src/estudio/presentation/desktop/pages/LibraryPage.qml").read_text(encoding="utf-8")
        filters = qml.split('objectName: "summarySubjectFilter"', 1)[1].split('    Widgets.Card {', 1)[0]
        self.assertIn('label: "Filtrar por asignatura"', filters)
        self.assertIn('onClicked: library.windowContext.subjectFilter=modelData.id', filters)
        self.assertIn('onClicked: library.windowContext.subjectFilter=""', filters)
        self.assertNotIn('subjectDialogFor', filters)
        self.assertNotIn('requestDeletion', filters)
        library = qml.split('objectName: "summarySubjectFilter"', 1)[0]
        for action in ("Añadir asignatura", "Editar asignatura", "Eliminar asignatura"):
            self.assertIn(action, library)

    def test_arc_uses_qml_text_and_explicit_visibility_handler(self):
        qml = (ROOT / "src/estudio" / "presentation/desktop" / "Main.qml").read_text(encoding="utf-8")
        arc = (ROOT / "src/estudio/presentation/desktop/widgets/DayArc.qml").read_text(encoding="utf-8")
        self.assertIn("model: arc.tickMinutes", arc)
        self.assertIn("font.family: arc.clockFont", arc)
        self.assertNotIn("fillText(", arc)
        self.assertRegex(qml, r"onVisibilityChanged:\s*function\(\)")
        self.assertIn("win.visibility !== Window.Minimized", qml)

    def test_home_overview_bounds_previews_and_preserves_chart_proportions(self):
        base = ROOT / "src/estudio/presentation/desktop"
        home = (base / "pages/HomePage.qml").read_text(encoding="utf-8")
        arc = (base / "widgets/DayArc.qml").read_text(encoding="utf-8")
        self.assertIn("columns: wide ? 2 : 1", home)
        self.assertNotIn("Layout.maximumHeight: homeOverview.wide", home)
        for name in ("homeJourneyCard", "homeAgendaColumn", "homeScheduleCard", "homePendingCard"):
            layout = home.split('objectName: "'+name+'"', 1)[1].split("Section {", 1)[0]
            self.assertIn("Layout.fillHeight: homeOverview.wide", layout, name)
        self.assertNotIn("Item { Layout.fillHeight: true }", home)
        self.assertNotIn("Layout.fillHeight: true", arc)
        self.assertIn("radiusY: radiusX * 8 / 9", arc)
        self.assertIn("Layout.maximumHeight: implicitHeight", arc)
        self.assertIn("anchors.verticalCenter: parent.verticalCenter", home)
        self.assertIn('objectName: "homeJourneyDivider"', home)
        self.assertIn("implicitHeight: 1; color: homeRoot.windowContext.line; opacity: .45", home)
        self.assertIn("dash.today.slice(0,5)", home)
        self.assertIn("dash.pending.slice(0,2)", home)
        self.assertIn("slot.endMin <= homeRoot.windowContext.dash.nowMin", home)
        self.assertIn('navigate("Exámenes")', home)

    def test_detail_bindings_are_qualified_and_block_has_no_trailing_semicolon(self):
        qml = (ROOT / "src/estudio/presentation/desktop/pages/LibraryPage.qml").read_text(encoding="utf-8")
        # QML statement blocks differ from JavaScript expression bindings:
        # a semicolon after a completed handler block is invalid QML.
        self.assertNotRegex(qml, r"\}\s*;\s*[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*\s*:")
        detail = qml.split("id: classDetailCard", 1)[1]
        for name in ("summaryBusy", "transcriptBusy", "visibleText", "showSkeleton"):
            self.assertRegex(detail, rf"property (?:bool|string) {name}:")
            # All references (other than the declaration itself) must use the
            # component id: Card aliases its default children into a layout.
            self.assertNotRegex(detail, rf"(?<![.\w]){name}\b(?!\s*:)")
        self.assertIn("property bool transcriptBusy: !!library.windowContext.detail.id", detail)
        self.assertIn("&& !!library.windowContext.cfg.localSummaries", qml)

    def test_scrollbar_uses_accent_with_sky_contrast(self):
        for altitude in (-60, -14, -7, -2.5, 2, 8, 20, 90):
            sky_colors = {**sky.palette(altitude), "altitude": altitude}
            for theme in ("sky", "light", "dark"):
                for accent in ("#2563EB", "#FF8A00", "#8844CC", "#FFFFFF", "#000000", "#88A8FF"):
                    p = appearance.palette({"theme": theme, "accent": "system"}, False, accent, sky_colors)
                    for key in ("top", "middle", "bottom"):
                        track_background = sky.mix(sky_colors[key], p["scrollTrackInk"], p["scrollTrackOpacity"])
                        self.assertGreaterEqual(appearance.contrast(track_background, sky_colors[key]), 1.4)
                        for track in (0, p["scrollTrackOpacity"], p["scrollTrackActiveOpacity"]):
                            background = sky.mix(sky_colors[key], p["scrollTrackInk"], track)
                            self.assertGreaterEqual(appearance.contrast(p["scrollAccent"], background), 3)
        day = appearance.palette({"theme": "sky", "accent": "solar"}, False, "#2563EB", {**sky.palette(30), "altitude": 30})
        night = appearance.palette({"theme": "sky", "accent": "solar"}, False, "#2563EB", {**sky.palette(-30), "altitude": -30})
        self.assertNotEqual(day["scrollAccent"], night["scrollAccent"])
        self.assertGreaterEqual(appearance.contrast(night["scrollAccent"], sky.mix(sky.palette(-30)["bottom"], night["scrollTrackInk"], night["scrollTrackOpacity"])), 3)

    def test_shared_scrollbar_uses_overflow_not_pointer_activity(self):
        qml = (ROOT / "src/estudio" / "presentation/desktop" / "Main.qml").read_text(encoding="utf-8")
        shared = qml.split('objectName: "pageScroll"', 1)[1].split('id: pageLoader', 1)[0]
        self.assertIn("contentHeight: pageColumn.implicitHeight", shared)
        self.assertIn("policy: scroll.hasOverflow ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff", shared)
        self.assertIn("visible: scroll.hasOverflow", shared)
        self.assertIn("width: scroll.width; height: implicitHeight", shared)
        self.assertNotIn("verticalBar.active ?", shared)
        self.assertIn("color: win.theme.scrollTrackInk", shared)
        self.assertIn("win.theme.scrollTrackActiveOpacity : win.theme.scrollTrackOpacity", shared)
        self.assertIn(" : win.scrollAccent", shared)

    def test_qml_calls_only_declared_backend_methods(self):
        path = ROOT / "src/estudio" / "presentation/desktop"
        qml = (path / "Main.qml").read_text(encoding="utf-8")
        module = ast.parse((path / "controller.py").read_text(encoding="utf-8"))
        controller = next(n for n in module.body if isinstance(n, ast.ClassDef) and n.name == "DesktopController")
        methods = {n.name for n in controller.body if isinstance(n, ast.FunctionDef)}
        qml += "\n" + "\n".join(file.read_text(encoding="utf-8") for group in ("pages", "widgets") for file in sorted((path / group).glob("*.qml")))
        for name in set(re.findall(r"\b(?:backend|pageBackend)\.([A-Za-z_]\w*)\s*\(", qml)):
            self.assertIn(name, methods, f"Missing backend method {name}")
        for asset in (path / "icons").glob("*.svg"):
            self.assertTrue(asset.stat().st_size > 30)
        self.assertNotIn("QtWebEngine", qml)


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 not installed; install the project with python -m pip install -e .")
class QtSmokeTests(unittest.TestCase):
    def test_load_and_navigate_native_qml(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ.setdefault("QT_QUICK_BACKEND", "software")
        from PySide6.QtCore import QUrl, QCoreApplication, qInstallMessageHandler
        from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine
        from shiboken6 import delete, isValid
        from PySide6.QtQuickControls2 import QQuickStyle
        from PySide6.QtWidgets import QApplication
        from estudio.presentation.desktop.controller import DesktopController
        from estudio.presentation.desktop.icon_provider import IconProvider
        from PySide6.QtCore import QSize, QObject, QMetaObject, QPointF, Qt
        from PySide6.QtTest import QTest
        QQuickStyle.setStyle("Basic")
        app = QApplication.instance() or QApplication([])
        from PySide6.QtGui import QIcon
        from estudio.presentation.desktop.desktop_runtime import DesktopRuntime
        icon_source = SimpleNamespace(icon=QIcon(str(ROOT / "src/estudio" / "presentation/desktop" / "icons" / "sun.svg")))
        error_pixmap = DesktopRuntime._status_icon(icon_source, "error").pixmap(64, 64).toImage()
        record_pixmap = DesktopRuntime._status_icon(icon_source, "recording").pixmap(64, 64).toImage()
        # The centre of the red error badge is white; the recording badge stays red.
        self.assertGreater(error_pixmap.pixelColor(50, 50).green(), 200)
        self.assertLess(record_pixmap.pixelColor(50, 50).green(), 150)
        session = SimpleNamespace(repository=object(), motor=SimpleNamespace(activo=False, _hilo_trans=None), finish_session=lambda: None)
        controller = DesktopController(session, SimpleNamespace(cargar=sample_config), object(), device_choices=[])
        controller._model = dashboard_model.dashboard(sample_config(), sample_records(), set(), datetime(2026, 11, 23, 9, 15))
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
                engine.load(QUrl.fromLocalFile(str(ROOT / "src/estudio" / "presentation/desktop" / "Main.qml")))
                self.assertTrue(engine.rootObjects(), "QML load failed: " + "\n".join(warnings))
                window = engine.rootObjects()[0]
                # The celestial bodies must be positioned on the very first
                # layout, without an animated trip from their old geometry.
                def visual_item(root, name):
                    if root.objectName() == name:
                        return root
                    for child in root.childItems():
                        result = visual_item(child, name)
                        if result is not None:
                            return result
                    return None

                for name in ("sun", "moon"):
                    orb = visual_item(window.contentItem(), name + "Orb")
                    self.assertIsNotNone(orb, name)
                    pos = controller._model["sky"]["celestial"][name]
                    self.assertAlmostEqual(orb.x() + orb.width()/2, pos["x"]*orb.parentItem().width(), delta=1)
                    self.assertAlmostEqual(orb.y() + orb.height()/2, pos["y"]*orb.parentItem().height(), delta=1)

                # Subject-first library: ten recent classes, full history,
                # and subject detail still using the existing class rows.
                saved_model = copy.deepcopy(controller._model)
                lib_cfg = sample_config()
                lib_cfg["asignaturas"].append({"id":"web", "nombre":"Desarrollo web", "color":"#2563EB"})
                lib_records = [dict(copy.deepcopy(sample_records()[0]), id=f"2026-11-{n:02d}_090000_math") for n in range(1,13)]
                controller._model = dashboard_model.dashboard(lib_cfg, lib_records, set(), datetime(2026, 11, 23, 9, 15))
                controller.modelChanged.emit()
                window.setProperty("page", "Clases")
                QTest.qWait(80)
                library = window.findChild(QObject, "classLibrary")
                rows = window.findChild(QObject, "libraryClassRows")
                self.assertTrue(library.property("overview"))
                self.assertEqual(window.findChild(QObject, "subjectCards").property("count"), 2)
                for name, expected in (("subjectAudio-web", "No hay clases grabadas"),
                                       ("subjectSummaries-web", "No hay resúmenes disponibles"),
                                       ("subjectPending-web", "No hay tareas ni exámenes pendientes"),
                                       ("subjectSummaries-math", "12 resúmenes disponibles")):
                    item = visual_item(window.contentItem(), name)
                    self.assertIsNotNone(item, name)
                    self.assertEqual(item.property("text"), expected)

                self.assertEqual(rows.property("count"), 10)
                window.setProperty("libraryAllHistory", True)
                QTest.qWait(30)
                self.assertEqual(rows.property("count"), 12)
                window.setProperty("subjectFilter", "web")
                QTest.qWait(30)
                self.assertTrue(library.property("subjectOpen"))
                self.assertEqual(rows.property("count"), 0)
                window.setProperty("subjectFilter", "math")
                QTest.qWait(30)
                self.assertEqual(rows.property("count"), 12)
                window.setProperty("subjectFilter", "")
                window.setProperty("libraryAllHistory", False)
                controller._model = saved_model
                controller.modelChanged.emit()
                window.setProperty("page", "Inicio")
                QTest.qWait(50)
                # The extracted schedule page still opens the window-owned editor.
                saved_ready = controller._ready
                controller._ready = True
                controller.busyChanged.emit()
                controller._model = dashboard_model.dashboard(lib_cfg, lib_records, set(), datetime(2026, 11, 23, 9, 15))
                controller.modelChanged.emit()
                window.setProperty("page", "Horario")
                QTest.qWait(60)
                self.assertIsNotNone(visual_item(window.contentItem(), "schedulePageView"))
                add_slot = visual_item(window.contentItem(), "addScheduleSlot")
                self.assertIsNotNone(add_slot)
                self.assertTrue(add_slot.property("enabled"))
                self.assertTrue(QMetaObject.invokeMethod(add_slot, "clicked"))
                QTest.qWait(40)
                schedule_dialog = window.findChild(QObject, "scheduleEditDialog")
                self.assertIsNotNone(schedule_dialog)
                self.assertTrue(schedule_dialog.property("visible"))
                self.assertEqual(schedule_dialog.property("slotIndex"), -1)
                QMetaObject.invokeMethod(schedule_dialog, "reject")
                controller._ready = saved_ready
                controller.busyChanged.emit()
                controller._model = saved_model
                controller.modelChanged.emit()
                window.setProperty("page", "Inicio")
                QTest.qWait(50)
                # Tasks and exams share the grouped view, with independent category filters.
                controller._model = task_filter_dashboard()
                controller.modelChanged.emit()
                window.setProperty("page", "Tareas")
                QTest.qWait(80)
                task_view = visual_item(window.contentItem(), "taskOverview")
                self.assertIsNotNone(task_view)
                self.assertEqual(task_view.property("visibleCount"), 3)
                self.assertEqual(window.findChild(QObject, "taskSubjectGroups").property("count"), 2)
                task_view.setProperty("selectedGroup", "subject:math")
                QTest.qWait(40)
                self.assertEqual(task_view.property("visibleCount"), 1)
                self.assertIsNotNone(visual_item(window.contentItem(), "taskGroup-subject:math"))
                task_view.setProperty("dateIndex", 1)
                QTest.qWait(30)
                self.assertEqual(task_view.property("visibleCount"), 0)
                self.assertTrue(visual_item(window.contentItem(), "taskEmptyState").isVisible())
                task_view.setProperty("statusIndex", 1)
                QTest.qWait(30)
                self.assertEqual(task_view.property("visibleCount"), 1)
                task_view.setProperty("statusIndex", 2)
                task_view.setProperty("dateIndex", 4)
                QTest.qWait(30)
                self.assertEqual(task_view.property("visibleCount"), 1)
                window.setProperty("page", "Exámenes")
                QTest.qWait(50)
                task_view = visual_item(window.contentItem(), "taskOverview")
                self.assertEqual(task_view.property("selectedGroup"), "")
                self.assertEqual(task_view.property("statusIndex"), 0)
                self.assertEqual(task_view.property("dateIndex"), 0)
                self.assertEqual(task_view.property("visibleCount"), 2)
                task_view.setProperty("dateIndex", 2)
                QTest.qWait(30)
                self.assertEqual(task_view.property("visibleCount"), 2)
                task_view.setProperty("dateIndex", 4)
                QTest.qWait(30)
                self.assertEqual(task_view.property("visibleCount"), 0)
                controller._model = saved_model
                controller.modelChanged.emit()
                window.setProperty("page", "Inicio")
                QTest.qWait(50)
                # One page: switching the time range updates all its cards.
                stats_cfg = sample_config()
                window.setProperty("page", "Estadísticas")
                QTest.qWait(60)
                self.assertTrue(visual_item(window.contentItem(), "activityStatistics").isVisible())
                statistics_model.save_statistics_range(stats_cfg, "7d")
                controller._model = dashboard_model.dashboard(stats_cfg, sample_records(), set(), datetime(2026, 11, 23, 9, 15))
                controller.modelChanged.emit()
                QTest.qWait(80)
                previous_width = window.width()
                window.setWidth(1440)
                QTest.qWait(80)
                calendar_card = visual_item(window.contentItem(), "statsCalendarCard")
                insights_card = visual_item(window.contentItem(), "statsInsightsCard")
                self.assertAlmostEqual(calendar_card.y(), insights_card.y(), delta=1)
                self.assertAlmostEqual(calendar_card.height(), insights_card.height(), delta=1)
                window.setWidth(previous_width)
                QTest.qWait(80)
                plot = visual_item(window.contentItem(), "dailyStatisticsPlot")
                self.assertTrue(plot.isVisible())
                self.assertEqual(plot.property("selectedDay"), 6)
                self.assertEqual(visual_item(window.contentItem(), "dailyStatisticsSelection").property("text"), "23/11/2026 · 1 h 00 min · 1 clase")
                self.assertEqual(window.findChild(QObject, "subjectStatisticsRows").property("count"), 1)
                plot.setProperty("selectedDay", 5)
                QTest.qWait(30)
                self.assertEqual(visual_item(window.contentItem(), "dailyStatisticsSelection").property("text"), "22/11/2026 · 0 min · No hay clases")
                statistics_model.save_statistics_range(stats_cfg, "28d")
                controller._model = dashboard_model.dashboard(stats_cfg, sample_records(), set(), datetime(2026, 11, 23, 9, 15))
                controller.modelChanged.emit()
                QTest.qWait(50)
                self.assertEqual(plot.property("bucketCount"), 5)
                self.assertEqual(plot.property("selectedDay"),4)
                window.setProperty("page", "Inicio")
                window.setProperty("page", "Estadísticas")
                QTest.qWait(60)
                self.assertTrue(visual_item(window.contentItem(), "activityStatistics").isVisible())
                controller._model = dashboard_model.dashboard(stats_cfg, [], set(), datetime(2026, 11, 23, 9, 15))
                controller.modelChanged.emit()
                QTest.qWait(50)
                self.assertFalse(visual_item(window.contentItem(), "dailyStatisticsPlot").isVisible())
                controller._model = saved_model
                controller.modelChanged.emit()
                window.setProperty("page", "Inicio")
                QTest.qWait(50)
                # The extracted loading view must be selected by the same loader.
                controller._initializing = True
                controller.busyChanged.emit()
                QTest.qWait(50)
                self.assertIsNotNone(visual_item(window.contentItem(), "startupSkeleton"))
                controller._initializing = False
                controller.busyChanged.emit()
                QTest.qWait(50)
                self.assertIsNotNone(visual_item(window.contentItem(), "homeOverview"))
                # Log filtering and the page-to-window draft signal stay local.
                old_snapshot = copy.deepcopy(controller._snapshot)
                log_lines = ["19:00:00 Modelo listo: CPU", "19:00:01 Error transcribiendo: no disponible"]
                controller._snapshot = {**old_snapshot, "logs": log_lines, "logEntries": diagnostics.entries(log_lines)}
                controller.changed.emit()
                window.setProperty("page", "Registro")
                QTest.qWait(60)
                log_view = visual_item(window.contentItem(), "logPageView")
                self.assertIsNotNone(log_view)
                self.assertEqual(window.findChild(QObject, "logRows").property("count"), 2)
                log_view.setProperty("filter", "error")
                QTest.qWait(30)
                self.assertEqual(window.findChild(QObject, "logRows").property("count"), 1)
                log_view.setProperty("selected", log_lines[1])
                log_view.setProperty("selectedLevel", "error")
                report_button = visual_item(window.contentItem(), "reportSelectedLog")
                self.assertTrue(report_button.property("enabled"))
                self.assertTrue(QMetaObject.invokeMethod(report_button, "clicked"))
                QTest.qWait(40)
                report_dialog = window.findChild(QObject, "reportIssueDialog")
                self.assertTrue(report_dialog.property("visible"))
                self.assertTrue(window.findChild(QObject, "issueTitleField").property("text"))
                self.assertIn("Error transcribiendo", window.findChild(QObject, "issueBodyField").property("text"))
                QMetaObject.invokeMethod(report_dialog, "reject")
                controller._snapshot = old_snapshot
                controller.changed.emit()
                window.setProperty("page", "Inicio")
                QTest.qWait(50)
                # Home: test the actual loaded layout with a busy day, at two
                # viewport widths, then check empty and finished-day states.
                original_model = copy.deepcopy(controller._model)
                original_width = window.property("width")
                busy_cfg = sample_config()
                busy_cfg["horario"] = [
                    {"dia": "lunes", "inicio": f"{h:02d}:00", "fin": f"{h+1:02d}:00",
                     "asignatura": "math", "aula": "Aula " + "larga " * 20}
                    for h in range(8, 16)
                ]
                busy_records = sample_records()
                busy_records[0]["resumen"]["destacados"] *= 4
                controller._model = dashboard_model.dashboard(busy_cfg, busy_records, set(), datetime(2026, 11, 23, 16))
                controller._update_appearance()
                controller.modelChanged.emit()
                window.setProperty("width", 1500)
                QTest.qWait(120)
                overview = window.findChild(QObject, "homeOverview")
                journey = window.findChild(QObject, "homeJourneyCard")
                agenda = window.findChild(QObject, "homeAgendaColumn")
                chart = window.findChild(QObject, "homeDayArc")
                progress = window.findChild(QObject, "homeJourneyProgressBar")
                for item in (overview, journey, agenda, chart, progress):
                    self.assertIsNotNone(item)
                self.assertTrue(overview.property("wide"))
                self.assertAlmostEqual(journey.property("y"), agenda.property("y"), delta=2)
                self.assertGreaterEqual(agenda.property("x"), journey.property("x") + journey.property("width") - 1)
                self.assertAlmostEqual(journey.property("height"), agenda.property("height"), delta=2)
                self.assertGreater(chart.property("radiusY"), 0)
                content_area = window.findChild(QObject, "homeJourneyContentArea")
                content = window.findChild(QObject, "homeJourneyContent")
                divider = window.findChild(QObject, "homeJourneyDivider")
                title = window.findChild(QObject, "homeJourneyTitle")
                for item in (content_area, content, divider, title):
                    self.assertIsNotNone(item)
                def check_journey_geometry():
                    rx, ry = chart.property("radiusX"), chart.property("radiusY")
                    self.assertGreater(rx, 0)
                    self.assertAlmostEqual(ry, rx * 8 / 9, delta=1)
                    self.assertLessEqual(rx, 340)
                    self.assertAlmostEqual(chart.property("height"), ry + 59, delta=1)
                    self.assertAlmostEqual(content.property("y") * 2 + content.property("height"),
                                           content_area.property("height"), delta=2)
                    self.assertGreaterEqual(divider.property("y"), chart.property("y") + chart.property("height"))
                    self.assertGreaterEqual(title.property("y"), divider.property("y") + divider.property("height"))
                    self.assertAlmostEqual(divider.property("height"), 1, delta=.1)
                    self.assertAlmostEqual(divider.property("opacity"), .45, delta=.01)
                check_journey_geometry()
                self.assertEqual(progress.property("value"), 8)
                self.assertEqual(window.findChild(QObject, "homeJourneyTitle").property("text"), "Jornada finalizada")
                self.assertEqual(window.findChild(QObject, "homeSchedulePreview").property("count"), 5)
                self.assertEqual(window.findChild(QObject, "homePendingPreview").property("count"), 2)
                schedule_card = window.findChild(QObject, "homeScheduleCard")
                pending_card = window.findChild(QObject, "homePendingCard")
                actions = window.findChild(QObject, "homeQuickActions")
                for item in (schedule_card, pending_card, actions):
                    self.assertIsNotNone(item)
                # Sweep the transition instead of testing only a maximized and
                # a narrow window; wrapping changes the agenda's implicit height.
                wide_widths = []
                narrow_widths = []
                for width in range(1500, 979, -20):
                    window.setProperty("width", width)
                    QTest.qWait(45)
                    if overview.property("wide"):
                        wide_widths.append(width)
                        self.assertAlmostEqual(journey.property("y"), agenda.property("y"), delta=2, msg=str(width))
                        self.assertAlmostEqual(journey.property("height"), agenda.property("height"), delta=2, msg=str(width))
                        self.assertAlmostEqual(pending_card.property("y") + pending_card.property("height"), agenda.property("height"), delta=2, msg=str(width))
                        self.assertAlmostEqual(schedule_card.property("y"), 0, delta=2)
                        self.assertEqual(actions.property("columns"), 4)
                    else:
                        narrow_widths.append(width)
                        self.assertGreaterEqual(agenda.property("y"), journey.property("y") + journey.property("height") - 1)
                        self.assertEqual(actions.property("columns"), 2)
                    check_journey_geometry()
                self.assertTrue(wide_widths)
                self.assertTrue(narrow_widths)
                window.setProperty("width", 980)
                QTest.qWait(120)
                self.assertFalse(overview.property("wide"))
                check_journey_geometry()
                self.assertAlmostEqual(journey.property("x"), agenda.property("x"), delta=2)
                self.assertAlmostEqual(journey.property("width"), agenda.property("width"), delta=2)
                self.assertGreaterEqual(agenda.property("y"), journey.property("y") + journey.property("height") - 1)
                controller._model = dashboard_model.dashboard({"asignaturas": [], "horario": [], "perfil": {}}, [], set(), datetime(2026, 11, 23, 16))
                controller._update_appearance()
                controller.modelChanged.emit()
                QTest.qWait(50)
                self.assertFalse(window.findChild(QObject, "homeJourneyProgress").property("visible"))
                self.assertEqual(window.findChild(QObject, "homeJourneyTitle").property("text"), "Tu día está libre")
                controller._model = original_model
                controller._update_appearance()
                controller.modelChanged.emit()
                window.setProperty("width", original_width)
                QTest.qWait(50)
                for theme in ("light", "dark"):
                    controller._model["appearance"]["theme"] = theme
                    controller._update_appearance()
                    controller.modelChanged.emit()
                    QTest.qWait(1100)
                    self.assertEqual(window.property("darkTheme"), theme == "dark")
                    self.assertFalse(window.findChild(QObject, "themeTransition").property("transitioning"))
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
                # Both the sample row and the surrounding settings cards use
                # the same draft values before any persistence call.
                saved_opacity = prefs.property("savedOpacity")
                saved_spacing = prefs.property("savedSpacing")
                preview_row = window.findChild(QObject, "appearancePreviewCards")
                appearance_card = window.findChild(QObject, "mainAppearanceCard")
                self.assertIsNotNone(preview_row)
                self.assertIsNotNone(appearance_card)
                for alpha, gap in ((75, 12), (100, 32)):
                    prefs.setProperty("draftOpacity", alpha)
                    prefs.setProperty("draftSpacing", gap)
                    QTest.qWait(30)
                    self.assertAlmostEqual(window.property("effectiveCardOpacity"), alpha/100, delta=.01)
                    self.assertAlmostEqual(appearance_card.property("color").alphaF(), alpha/100, delta=.01)
                    self.assertEqual(preview_row.property("spacing"), gap)
                    self.assertEqual(window.property("cardSpacing"), gap)
                prefs.setProperty("draftOpacity", saved_opacity)
                prefs.setProperty("draftSpacing", saved_spacing)
                prefs.setProperty("advancedOpen", False)
                QTest.qWait(30)
                self.assertFalse(advanced.property("visible"))
                for name in ("modelStorageAdvanced", "updateStorageAdvanced", "systemAdvancedOptions"):
                    section = window.findChild(QObject, name)
                    self.assertIsNotNone(section, name)
                    self.assertFalse(section.property("expanded"), name)
                    self.assertTrue(section.setProperty("expanded", True))
                    QTest.qWait(20)
                    section.setProperty("expanded", False)
                settings_page = window.findChild(QObject, "settingsPageView")
                self.assertIsNotNone(settings_page)
                self.assertTrue(settings_page.property("loaded"))
                depth = window.property("modalDepth")
                from unittest.mock import patch
                from estudio.presentation.desktop.controllers import preferences as preference_actions
                location_button = window.findChild(QObject, "requestIpLocationButton")
                self.assertIsNotNone(location_button)
                with patch.object(preference_actions, "detect_sky_location") as detect:
                    self.assertTrue(QMetaObject.invokeMethod(location_button, "clicked"))
                    QTest.qWait(100)
                    confirmation = window.findChild(QObject, "ipLocationDialog")
                    self.assertIsNotNone(confirmation)
                    self.assertTrue(confirmation.property("visible"))
                    self.assertIn("ipapi.co", confirmation.property("message"))
                    self.assertEqual(window.property("modalDepth"), depth + 1)
                    detect.assert_not_called()
                    QMetaObject.invokeMethod(confirmation, "reject")
                    QTest.qWait(200)
                    self.assertEqual(window.property("modalDepth"), depth)
                    detect.assert_not_called()
                    self.assertTrue(QMetaObject.invokeMethod(location_button, "clicked"))
                    QTest.qWait(100)
                    QMetaObject.invokeMethod(confirmation, "accept")
                    QTest.qWait(200)
                    detect.assert_called_once_with(controller)
                    self.assertEqual(window.property("modalDepth"), depth)
                controller.storageOverviewReady.emit({"totalSize": "1.0 MiB", "path": "test", "categories": [{"name": "Vulkan", "size": "1.0 MiB"}]})
                QTest.qWait(30)
                overview = window.findChild(QObject, "storageOverviewDialog")
                self.assertIsNotNone(overview)
                self.assertTrue(overview.property("visible"))
                QMetaObject.invokeMethod(overview, "reject")
                # All navigation rows use their real visual centre, rather
                # than the style's implicit delegate padding.
                for name in ("Inicio", "Clases", "Horario", "Grabaciones", "Resúmenes", "Tareas", "Exámenes", "Estadísticas", "Ajustes", "Registro"):
                    nav = visual_item(window.contentItem(), "navigationItem-" + name)
                    self.assertIsNotNone(nav, name)
                    centre = nav.mapToScene(QPointF(0, nav.height()/2)).y()
                    for part in ("navigationIcon", "navigationLabel"):
                        child = visual_item(nav, part)
                        self.assertIsNotNone(child, name + " " + part)
                        self.assertAlmostEqual(child.mapToScene(QPointF(0, child.height()/2)).y(), centre, delta=1.5)

                # Hybrid systems expose both acceleration options; AMD-only enables Vulkan.
                controller._ready = True
                controller._snapshot["loading"] = False
                controller.busyChanged.emit()
                controller.changed.emit()
                QTest.qWait(50)
                for name, initial in (("startMargin", 5), ("breakMargin", 15), ("endMargin", 10)):
                    tile = visual_item(window.contentItem(), name)
                    stepper = visual_item(window.contentItem(), name + "Spin")
                    self.assertIsNotNone(tile, name)
                    self.assertIsNotNone(stepper, name)
                    self.assertEqual(stepper.property("value"), initial)
                    self.assertTrue(stepper.property("editable"))
                    self.assertEqual(stepper.property("from"), 0)
                    self.assertEqual(stepper.property("to"), 120)
                    self.assertGreaterEqual(stepper.width(), 120)
                    self.assertLessEqual(stepper.width(), 168.5)
                    self.assertAlmostEqual(stepper.mapToScene(QPointF(stepper.width()/2, 0)).x(),
                                           tile.mapToScene(QPointF(tile.width()/2, 0)).x(), delta=1.5)
                    stepper.setProperty("value", 120)
                    self.assertEqual(tile.property("value"), 120)
                    QMetaObject.invokeMethod(stepper, "increase")
                    self.assertEqual(tile.property("value"), 120)
                    QMetaObject.invokeMethod(stepper, "decrease")
                    self.assertEqual(tile.property("value"), 119)
                    stepper.setProperty("value", initial)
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
                    track = page_bar.findChild(QObject, "pageScrollTrack")
                    self.assertIsNotNone(track)
                    self.assertAlmostEqual(track.property("width"), 10, delta=.5)
                    self.assertAlmostEqual(thumb.property("width"), 9, delta=.5)
                    self.assertAlmostEqual(track.mapToScene(QPointF(track.width()/2, 0)).x(),
                                           thumb.mapToScene(QPointF(thumb.width()/2, 0)).x(), delta=1)
                    self.assertAlmostEqual(track.mapToScene(QPointF(track.width()/2, 0)).x(),
                                           viewport.mapToScene(QPointF(viewport.width()-12.5, 0)).x(), delta=1)
                    if not page_bar.property("hovered") and not page_bar.property("pressed"):
                        self.assertEqual(thumb.property("color"), window.property("scrollAccent"))
                    # A real wheel event over the gutter advances one normal
                    # mouse notch, rather than a tiny increment or double scroll.
                    from PySide6.QtCore import QPoint
                    from PySide6.QtGui import QWheelEvent
                    viewport.setProperty("contentY", 0.0)
                    point = viewport.mapToScene(QPointF(9, 80))
                    def wheel_step(delta):
                        event = QWheelEvent(point, QPointF(window.mapToGlobal(point.toPoint())), QPoint(), QPoint(0, delta), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
                        QCoreApplication.sendEvent(window, event)
                        QTest.qWait(120)
                    wheel_step(-120)
                    self.assertAlmostEqual(viewport.property("contentY"), 90, delta=2)
                    wheel_step(120)
                    self.assertAlmostEqual(viewport.property("contentY"), 0, delta=2)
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
                self.assertAlmostEqual(bar.property("height"), 28, delta=1)
                footer_log = visual_item(window.contentItem(), "footerLog")
                self.assertIsNotNone(footer_log)
                self.assertLessEqual(footer_log.height(), bar.property("height"))
                self.assertAlmostEqual(footer_log.mapToScene(QPointF(0, footer_log.height()/2)).y(),
                                       bar.mapToScene(QPointF(0, bar.height()/2)).y(), delta=1)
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
                # Simulate both preparation phases without downloading a model.
                saved_appearance = copy.deepcopy(controller._model["appearance"])
                controller._model["appearance"]["skyMotion"] = False
                controller.modelChanged.emit()
                controller._snapshot["modelPreparation"] = {"phase": "downloading", "text": "model.bin (5/5)", "percent": 35}
                controller.changed.emit()
                window.setProperty("page", "Grabaciones")
                QTest.qWait(100)
                spinner = visual_item(window.contentItem(), "modelPreparationSpinner")
                progress = visual_item(window.contentItem(), "modelPreparationProgress")
                fill = visual_item(window.contentItem(), "modelPreparationFill")
                gaps = visual_item(window.contentItem(), "modelPreparationGaps")
                self.assertTrue(spinner.isVisible())
                self.assertFalse(progress.property("indeterminate"))
                self.assertTrue(fill.isVisible())
                self.assertFalse(gaps.isVisible())
                self.assertEqual(fill.property("radius"), 0)
                self.assertAlmostEqual(fill.width(), fill.parentItem().width() * 0.35, delta=1)
                dots = [visual_item(window.contentItem(), f"modelPreparationDot-{i}") for i in range(12)]
                positions = [(dot.x(), dot.y()) for dot in dots]
                self.assertEqual(len(set(positions)), 12)
                self.assertTrue(all(dot.width() == dot.height() for dot in dots))
                spinner.setProperty("phase", 0)
                QCoreApplication.processEvents()
                self.assertGreater(dots[0].opacity(), dots[1].opacity())
                spinner.setProperty("phase", 1)
                QCoreApplication.processEvents()
                self.assertGreater(dots[1].opacity(), dots[0].opacity())
                self.assertEqual(positions, [(dot.x(), dot.y()) for dot in dots])
                QTest.qWait(120)
                self.assertEqual(spinner.property("phase"), 1)
                # Unknown totals retain an indeterminate bar; loading never shows a stale percentage.
                controller._snapshot["modelPreparation"] = {"phase": "downloading", "text": "model.bin", "percent": None}
                controller.changed.emit()
                QCoreApplication.processEvents()
                self.assertTrue(spinner.isVisible())
                self.assertTrue(progress.property("indeterminate"))
                self.assertTrue(gaps.isVisible())
                controller._snapshot["modelPreparation"] = {"phase": "loading", "text": "small · CPU", "percent": 100}
                controller.changed.emit()
                QCoreApplication.processEvents()
                self.assertFalse(spinner.isVisible())
                self.assertTrue(progress.property("indeterminate"))
                self.assertTrue(gaps.isVisible())
                self.assertFalse(fill.isVisible())
                gap_items = [visual_item(window.contentItem(), f"modelPreparationGap-{i}") for i in range(3)]
                gap_positions = [gap.x() for gap in gap_items]
                self.assertEqual(len(set(gap_positions)), 3)
                QTest.qWait(120)
                self.assertEqual(gap_positions, [gap.x() for gap in gap_items])
                controller._model["appearance"]["skyMotion"] = True
                controller.modelChanged.emit()
                initial_travel = gaps.property("travel")
                deadline = monotonic() + 2
                while gaps.property("travel") == initial_travel and monotonic() < deadline:
                    QTest.qWait(20)
                self.assertNotEqual(gaps.property("travel"), initial_travel)
                controller._model["appearance"] = saved_appearance
                controller.modelChanged.emit()
                controller._snapshot.pop("modelPreparation", None)
                window.setProperty("page", "Inicio")
                controller._snapshot.update(loading=False, modelReady=False)
                controller.changed.emit()
                QTest.qWait(50)
                self.assertEqual(window.property("activityKind"), "error")
                controller._snapshot.update(modelReady=True)
                controller.changed.emit()
                QTest.qWait(50)
                self.assertEqual(window.property("activityKind"), "idle")
                # A pending summary opens directly in its own section. Delay
                # the worker deterministically, without touching a real store.
                from unittest.mock import patch
                window.setProperty("page", "Resúmenes")
                window.setProperty("subjectFilter", "math")
                QTest.qWait(80)
                cid = sample_records()[0]["id"]
                open_button = visual_item(window.contentItem(), "openClass-" + cid)
                self.assertIsNotNone(open_button)
                with patch.object(controller, "_submit", return_value=True):
                    self.assertTrue(QMetaObject.invokeMethod(open_button, "clicked"))
                QTest.qWait(50)
                self.assertEqual(window.property("page"), "Resúmenes")
                self.assertEqual(controller.requestedClassId, cid)
                self.assertTrue(visual_item(window.contentItem(), "detailLoadingCard").isVisible())
                self.assertFalse(visual_item(window.contentItem(), "summarySubjectFilter").isVisible())
                back = visual_item(window.contentItem(), "contextBackButton")
                self.assertIsNotNone(back)
                self.assertTrue(back.isVisible())
                self.assertTrue(QMetaObject.invokeMethod(back, "clicked"))
                QTest.qWait(50)
                self.assertEqual(window.property("page"), "Resúmenes")
                self.assertEqual(window.property("subjectFilter"), "math")
                self.assertEqual(controller.requestedClassId, "")
                self.assertTrue(visual_item(window.contentItem(), "summarySubjectFilter").isVisible())
                window.setProperty("page", "Grabaciones")
                controller._snapshot.update(active=True, recording=True, mode="manual", liveClassId="loading-demo", liveSegments=[])
                controller.changed.emit()
                QTest.qWait(80)
                loading = visual_item(window.contentItem(), "liveTranscriptSkeleton")
                self.assertTrue(loading.isVisible())
                for _ in range(3):
                    controller._snapshot["seconds"] += 1
                    controller.changed.emit()
                    QTest.qWait(70)
                    self.assertIs(visual_item(window.contentItem(), "liveTranscriptSkeleton"), loading)
                    self.assertTrue(loading.isVisible())
                    self.assertEqual(loading.opacity(), 1)
                controller._snapshot.update(active=False, recording=False, mode="")
                controller.changed.emit()
                # Live transcript is unbounded, incremental and does not jump
                # to the end while the user is reading an earlier fragment.
                controller._snapshot.update(liveClassId="live-a", liveSubject="Matemáticas",
                    liveSegments=[{"time": f"00:{i//60:02d}:{i%60:02d}", "text": f"Fragmento {i}"} for i in range(100)])
                controller.changed.emit()
                window.setProperty("page", "Grabaciones")
                live = window.findChild(QObject, "liveTranscriptList")
                self.assertIsNotNone(live)

                def assert_live_end(expected_count):
                    # QML lays out virtualized delegates asynchronously. Let the
                    # event loop settle without forcing the scroll position.
                    deadline = monotonic() + 2.0
                    while monotonic() < deadline:
                        if (live.property("count") == expected_count
                                and live.property("following") and live.property("atYEnd")):
                            break
                        QTest.qWait(20)
                    self.assertEqual(live.property("count"), expected_count)
                    self.assertTrue(live.property("following"))
                    self.assertTrue(live.property("atYEnd"),
                                    "Live transcript did not reach the end within 2 seconds")

                assert_live_end(100)
                live.setProperty("following", False)
                self.assertTrue(QMetaObject.invokeMethod(live, "positionViewAtBeginning"))
                QTest.qWait(50)
                y = live.property("contentY")
                controller._snapshot["liveSegments"] = controller._snapshot["liveSegments"] + [{"time":"00:02:00", "text":"Nuevo fragmento"}]
                controller.changed.emit()
                QTest.qWait(100)
                self.assertEqual(live.property("count"), 101)
                self.assertAlmostEqual(live.property("contentY"), y, delta=2)
                follow = window.findChild(QObject, "followLiveTranscript")
                self.assertTrue(follow.property("visible"))
                self.assertTrue(QMetaObject.invokeMethod(follow, "clicked"))
                assert_live_end(101)
                controller._snapshot.update(liveClassId="live-b", liveSegments=[{"time":"00:00:00", "text":"Otra clase"}])
                controller.changed.emit()
                QTest.qWait(50)
                self.assertEqual(live.property("count"), 1)
                controller._snapshot.update(liveClassId="", liveSubject="", liveSegments=[])
                controller.changed.emit()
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
                profile_field = visual_item(window.contentItem(), "profileNameField")
                profile_card = visual_item(window.contentItem(), "profileSettingsCard")
                save_notice = visual_item(window.contentItem(), "profileSaveNotice")
                save_button = visual_item(window.contentItem(), "saveProfileButton")
                self.assertFalse(profile_card.property("pendingChanges"))
                self.assertFalse(save_notice.isVisible())
                profile_field.setProperty("text", "Nombre de prueba")
                QTest.qWait(40)
                self.assertTrue(profile_card.property("pendingChanges"))
                self.assertTrue(save_notice.isVisible())
                self.assertEqual(save_notice.property("noticeIcon"), "circle-alert")
                self.assertTrue(save_button.property("enabled"))
                profile_field.setProperty("text", controller._settings.get("name", ""))
                QTest.qWait(40)
                self.assertFalse(profile_card.property("pendingChanges"))
                self.assertFalse(save_notice.isVisible())
                back = visual_item(window.contentItem(), "contextBackButton")
                self.assertTrue(back.isVisible())
                self.assertTrue(QMetaObject.invokeMethod(back, "clicked"))
                QTest.qWait(50)
                self.assertEqual(window.property("page"), "Inicio")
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
                rec["resumen"].update(puntos_clave=["Key point"], conceptos=[{"termino": "Vector", "explicacion": "Direction"}], tareas=["Homework"])
                controller._detail_id = cid
                controller._detail = {"id": cid, "title": "Álgebra", "subject": "Matemáticas", "date": rec["fecha"], "subjectId": "math", **classes_model.class_state(rec, ""), "summary": documents_model.class_document(rec), "summaryHtml": documents_model.printable_html(documents_model.class_document(rec)), "summarySections": documents_model.summary_sections(rec), "transcript": documents_model.transcription_text(rec), "segments": transcript_model.transcription_segments(rec), "error": ""}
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
                tabs.setProperty("currentIndex", 0)
                original_size = window.size()
                for width, columns in ((1600, 2), (980, 1)):
                    window.resize(width, original_size.height())
                    QTest.qWait(120)
                    grid = visual_item(window.contentItem(), "summaryGrid")
                    self.assertTrue(grid.isVisible())
                    self.assertEqual(grid.property("columns"), columns)
                    cards = [visual_item(window.contentItem(), "summaryCard-" + key)
                             for key in ("summary", "keyPoints", "concepts", "tasks", "highlights")]
                    self.assertTrue(all(card is not None and card.isVisible() and card.height() > 0 for card in cards))
                    self.assertAlmostEqual(cards[0].width(), grid.width(), delta=2)
                    for card in cards:
                        self.assertGreater(card.width(), 100)
                window.resize(original_size)
                QTest.qWait(80)
                self.assertTrue(tabs.setProperty("currentIndex", 1))
                self.assertEqual(tabs.property("currentIndex"), 1)
                self.assertFalse(visual_item(window.contentItem(), "summaryGrid").isVisible())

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
                self.assertFalse(visual_item(window.contentItem(), "summaryGrid").isVisible())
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
                    QTest.qWait(60)
                    if popup.property("modal"):
                        self.assertGreater(window.property("modalDepth"), 0)
                    if name in ("recordingPermission", "autoPermission"):
                        self.assertGreaterEqual(popup.property("width"), 600)
                        self.assertGreater(popup.property("width"), popup.property("height"))
                    self.assertTrue(QMetaObject.invokeMethod(popup, "close"))
                    QTest.qWait(80)
                    self.assertEqual(window.property("modalDepth"), 0)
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
