"""Check shared QML resource boundaries and the real inline adapter contract."""
import importlib.util
import os
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / 'src/estudio/presentation/desktop'
CONTROLS = {'JIcon', 'Small', 'Body', 'Head', 'JField', 'JArea', 'JCheck',
            'JCombo', 'JSpin', 'Section', 'SkeletonBlock'}
sys.path.insert(0, str(ROOT / 'src'))


def adapters(filename):
    source = (DESKTOP / filename).read_text(encoding='utf-8')
    return re.findall(r'^    component (\w+) : Shared\.\1 \{[^\n]+\}$', source, re.M)


class SharedResourceTests(unittest.TestCase):
    def test_both_windows_use_the_same_explicit_adapters(self):
        for filename in ('Main.qml', 'Setup.qml'):
            source = (DESKTOP / filename).read_text(encoding='utf-8')
            self.assertIn('import "controls" as Shared', source)
            self.assertEqual(set(adapters(filename)), CONTROLS)
            for name in CONTROLS:
                extra = '; headingFont: displayFont' if name == 'Head' else ''
                self.assertIn(f'component {name} : Shared.{name} {{ themeWindow: win{extra} }}', source)
                self.assertNotRegex(source, rf'component {name} : (?!Shared\.)')

    def test_resources_are_packaged_and_do_not_use_window_ids(self):
        self.assertEqual({p.stem for p in (DESKTOP / 'controls').glob('*.qml')}, CONTROLS)
        for name in CONTROLS:
            source = (DESKTOP / 'controls' / f'{name}.qml').read_text(encoding='utf-8')
            self.assertIn('required property var themeWindow', source)
            self.assertNotRegex(source, r'\b(?:win|backend|setup)\.')
        package = (ROOT / 'pyproject.toml').read_text(encoding='utf-8')
        self.assertIn('presentation/desktop/controls/*.qml', package)
        workflow = (ROOT / '.github/workflows/compilar.yml').read_text(encoding='utf-8')
        for sep in (';', ':'):
            self.assertIn(f'src/estudio/presentation/desktop/controls{sep}estudio/presentation/desktop/controls', workflow)


    def test_desktop_widgets_and_pages_have_explicit_context(self):
        main = (DESKTOP / 'Main.qml').read_text(encoding='utf-8')
        widgets = {'JButton', 'SoftShadow', 'Card', 'JMenuItem', 'JMenu',
                   'Pill', 'Empty', 'Separator', 'PageTitle', 'TaskRow',
                   'AutoSummaryControl', 'ScheduleRow', 'ClassRow', 'JTab', 'DayArc', 'Wave',
                   'DesktopSwitch', 'MarginTile', 'Avatar', 'SaveNotice', 'AdvancedOptions',
                   'JDialog', 'PermissionDialog', 'ConfirmationDialog'}
        pages = {'InitialLoadingPage', 'TasksPage', 'StatisticsPage', 'LogPage',
                 'HomePage', 'RecordingPage', 'LibraryPage', 'SchedulePage', 'SettingsPage'}
        for folder, expected, context in (('widgets', widgets, 'themeWindow'),
                                          ('pages', pages, 'windowContext')):
            self.assertEqual({p.stem for p in (DESKTOP / folder).glob('*.qml')}, expected)
            for name in expected:
                source = (DESKTOP / folder / f'{name}.qml').read_text(encoding='utf-8')
                if name in ('PermissionDialog', 'ConfirmationDialog'):
                    self.assertRegex(source, r'(?m)^JDialog \{')
                else:
                    self.assertIn(f'required property var {context}', source)
                self.assertNotRegex(source, r'\b(?:win|backend|uiFont|displayFont|monoFont)\b')
                self.assertNotIn('Main.qml', source)
                consumers = main if folder == 'pages' else main + '\n'.join(
                    path.read_text(encoding='utf-8') for path in (DESKTOP / 'pages').glob('*.qml'))
                self.assertRegex(consumers, rf'(?:Widgets|Pages)\.{name} \{{')
            package = (ROOT / 'pyproject.toml').read_text(encoding='utf-8')
            self.assertIn(f'presentation/desktop/{folder}/*.qml', package)
            workflow = (ROOT / '.github/workflows/compilar.yml').read_text(encoding='utf-8')
            for sep in (';', ':'):
                self.assertIn(f'src/estudio/presentation/desktop/{folder}{sep}estudio/presentation/desktop/{folder}', workflow)
        shadow = (DESKTOP / 'widgets/SoftShadow.qml').read_text(encoding='utf-8')
        for asset in ('card-shadow-dark.png', 'card-shadow-light.png'):
            self.assertIn(f'../assets/{asset}', shadow)
            self.assertTrue((DESKTOP / 'assets' / asset).is_file())
        log = (DESKTOP / 'pages/LogPage.qml').read_text(encoding='utf-8')
        self.assertIn('signal reportRequested(string title, string body)', log)
        self.assertIn('logRoot.reportRequested(draft.title, draft.body)', log)
        self.assertIn('if (!draft.title) return', log)
        self.assertNotIn('reportDialog', log)
        self.assertIn('onReportRequested: function(title, body)', main)


    def test_academic_and_recording_pages_keep_dialog_ownership_in_window(self):
        main = (DESKTOP / 'Main.qml').read_text(encoding='utf-8')
        resources = [DESKTOP / 'pages' / (name + 'Page.qml')
                     for name in ('Home', 'Recording', 'Library', 'Schedule')]
        resources.extend(DESKTOP / 'widgets' / (name + '.qml')
                         for name in ('ClassRow', 'ScheduleRow'))
        for path in resources:
            source = path.read_text(encoding='utf-8')
            self.assertNotRegex(source, r'\b(?:confirmDelete|moveDialog|movePicker|stopDialog|modeDialog|recordSubject|autoDialog|importDialog|regenerate|slotDay|slotStart|slotEnd|search|scroll)\b')
            for action in re.findall(r'\.(request(?:Deletion|MoveClass|RecordingStop|SubjectChange|AutomaticRecording|ScheduleImport|Regeneration|ScheduleAt)|setLibraryQuery|selectLibrarySubject)\(', source):
                self.assertIn('function ' + action + '(', main)
        self.assertIn('confirmDelete.open()', main)
        self.assertIn('moveDialog.open()', main)
        self.assertIn('stopDialog.open()', main)
        self.assertIn('autoDialog.open()', main)
        self.assertIn('if (!dash.subjects.length) { subjectDialogFor(null); return }', main)
        self.assertIn('slotEnd.text = minute===1380 ? "23:59"', main)
        self.assertIn('scroll.contentY = 0', main)


    def test_settings_keeps_confirmation_and_preview_contracts(self):
        main = (DESKTOP / 'Main.qml').read_text(encoding='utf-8')
        settings = (DESKTOP / 'pages/SettingsPage.qml').read_text(encoding='utf-8')
        self.assertIn('property alias cardPreview: mainSkyOptions', settings)
        self.assertIn('var flick = prefs.pageScroll', settings)
        self.assertIn('pageScroll: scroll', main)
        self.assertNotRegex(settings, r'\b[a-zA-Z]+Dialog\b')
        requests = set(re.findall(r'windowContext\.(request\w+)\(', settings))
        self.assertEqual(len(requests), 16)
        for request in requests:
            self.assertRegex(main, rf'function {request}\([^)]*\) \{{[^\n]*\.open\(\)')
        for method in ('removeStoredModel', 'downloadStoredModel', 'pruneStoredBlobs',
                       'removeAcceleratorModel', 'cleanUpdateStorage', 'detectSkyLocation',
                       'cleanTestStartups', 'installCuda', 'installAcceleration', 'installVulkan'):
            self.assertNotIn(f'pageBackend.{method}(', settings)
            self.assertIn(f'onAccepted: backend.{method}(', main)
        self.assertIn('onAccepted: backend.stopAndExit()', main)
        self.assertIn('onAccepted: backend.chatAction("disconnect","")', main)
        confirmation = (DESKTOP / 'widgets/ConfirmationDialog.qml').read_text(encoding='utf-8')
        self.assertIn('text: confirmation.message', confirmation)
        self.assertNotIn('onAccepted:', confirmation)


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 not installed')
class SharedControlSmokeTests(unittest.TestCase):
    def test_inline_adapters_and_live_theme_binding(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        os.environ.setdefault('QT_QUICK_BACKEND', 'software')
        from PySide6.QtCore import QUrl, QObject
        from PySide6.QtGui import QColor
        from PySide6.QtQml import QQmlComponent, QQmlEngine
        from PySide6.QtQuickControls2 import QQuickStyle
        from PySide6.QtWidgets import QApplication
        from estudio.presentation.desktop.icon_provider import IconProvider
        from shiboken6 import delete

        QQuickStyle.setStyle('Basic')
        app = QApplication.instance() or QApplication([])
        engine = QQmlEngine()
        engine.addImageProvider('jornada-icons', IconProvider())
        engine.rootContext().setContextProperty('displayFont', 'Sans Serif')
        for filename in ('Main.qml', 'Setup.qml'):
            with self.subTest(window=filename):
                text = (DESKTOP / filename).read_text(encoding='utf-8')
                wrappers = '\n'.join(re.findall(r'^    component \w+ : Shared\.\w+ \{[^\n]+\}$', text, re.M))
                properties = '\n'.join('    property color '+name+': "#446688"' for name in (
                    'ink', 'mute', 'blue', 'accent', 'accentForeground', 'surface', 'paper',
                    'disabledColor', 'inputBorder', 'hoverColor', 'pressedColor', 'controlColor',
                    'controlInk', 'line'))
                fixture = '''import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "controls" as Shared
ApplicationWindow {
    id: win
    width: 600; height: 600; visible: false
    property var theme: ({menu: "#ffffff", menuHover: "#cccccc", menuSelected: "#aaaaaa"})
    function blend(a,b,t) { return Qt.rgba(a.r+(b.r-a.r)*t,a.g+(b.g-a.g)*t,a.b+(b.b-a.b)*t,1) }
''' + properties + '\n' + wrappers + '''
    ColumnLayout {
        JIcon { symbol: "home" }
        Small { text: "Small" }
        Body { objectName: "body"; text: "Body" }
        Head { text: "Head" }
        JField { text: "Field" }
        JArea { text: "Area" }
        JCheck { text: "Check" }
        JCombo { model: ["One", "Two"] }
        JSpin { value: 1 }
        Section { label: "Section" }
        SkeletonBlock {}
    }
}
'''
                component = QQmlComponent(engine)
                component.setData(fixture.encode('utf-8'), QUrl.fromLocalFile(str(DESKTOP / 'SharedControlFixture.qml')))
                root = component.create()
                self.assertIsNotNone(root, '\n'.join(error.toString() for error in component.errors()))
                try:
                    app.processEvents()
                    body = root.findChild(QObject, 'body')
                    self.assertIsNotNone(body)
                    self.assertEqual(body.property('color'), QColor('#446688'))
                    root.setProperty('ink', QColor('#aabbcc'))
                    app.processEvents()
                    self.assertEqual(body.property('color'), QColor('#aabbcc'))
                finally:
                    delete(root)
                    delete(component)
        delete(engine)


if __name__ == '__main__':
    unittest.main(verbosity=2)
