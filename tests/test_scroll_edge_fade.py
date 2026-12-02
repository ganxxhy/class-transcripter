"""Scroll edge mask integration and QML geometry regression checks."""
import importlib.util
import os
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
QML = ROOT / "src/estudio" / "presentation/desktop"


class ScrollFadeContract(unittest.TestCase):
    def test_application_setup_and_packaging_use_shared_mask(self):
        main = (QML / "Main.qml").read_text(encoding="utf-8")
        setup = (QML / "Setup.qml").read_text(encoding="utf-8")
        workflow = (ROOT / ".github/workflows/compilar.yml").read_text(encoding="utf-8")
        recording = (QML / "pages/RecordingPage.qml").read_text(encoding="utf-8")
        for name, source in (("pageFade", main), ("liveFade", recording)):
            self.assertIn(f"layer.enabled: {name}.active", source)
            self.assertIn(f"layer.effect: {name}.effect", source)
        self.assertIn("layer.effect: setupFade.effect", setup)
        self.assertIn("scrollbarGutter: verticalBar.width", main)
        for sep in (";", ":"):
            self.assertIn(f'ScrollEdgeFade.qml{sep}estudio/presentation/desktop', workflow)


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 not installed")
class ScrollFadeQmlTests(unittest.TestCase):
    def test_edges_overflow_and_resize(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        # Default CI path matches the application's existing QML smoke tests.
        if os.environ.get("ESTUDIO_TEST_SCROLL_RENDER") != "1":
            os.environ.setdefault("QT_QUICK_BACKEND", "software")
        from PySide6.QtCore import QObject, QUrl
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtQml import QQmlApplicationEngine
        from PySide6.QtQuick import QQuickWindow
        from PySide6.QtTest import QTest

        app = QGuiApplication.instance() or QGuiApplication([])
        engine = QQmlApplicationEngine()
        engine.loadData(b"""
import QtQuick
import QtQuick.Window
Window {
    width: 240; height: 180; visible: true; color: "#002244"
    Flickable {
        id: scroll; objectName: "probeScroll"; anchors.fill: parent
        clip: true; contentWidth: width; contentHeight: 540
        boundsBehavior: Flickable.StopAtBounds
        layer.enabled: fade.active
        layer.sourceRect: Qt.rect(0, 0, width, height)
        layer.effect: fade.effect
        Rectangle { width: scroll.width; height: scroll.contentHeight; color: "#ff0000" }
    }
    ScrollEdgeFade {
        id: fade; objectName: "probeFade"; viewport: scroll; scrollbarGutter: 16
    }
}
""", QUrl.fromLocalFile(str(QML / "ScrollFadeProbe.qml")))
        self.assertTrue(engine.rootObjects(), "ScrollEdgeFade QML did not load")
        window = engine.rootObjects()[0]
        self.assertIsInstance(window, QQuickWindow)
        scroll = window.findChild(QObject, "probeScroll")
        fade = window.findChild(QObject, "probeFade")
        self.assertIsNotNone(scroll)
        self.assertIsNotNone(fade)
        try:
            QTest.qWait(120)
            self.assertAlmostEqual(fade.property("topStrength"), 0)
            self.assertAlmostEqual(fade.property("bottomStrength"), 1)
            scroll.setProperty("contentY", 14.0)
            QTest.qWait(20)
            self.assertAlmostEqual(fade.property("topStrength"), 0.5)
            scroll.setProperty("contentY", 100.0)
            QTest.qWait(120)
            self.assertAlmostEqual(fade.property("topStrength"), 1)
            self.assertAlmostEqual(fade.property("bottomStrength"), 1)
            if os.environ.get("ESTUDIO_TEST_SCROLL_RENDER") == "1":
                self.assertTrue(fade.property("active"), "GPU effect not active")
                image = window.grabWindow()
                self.assertFalse(image.isNull(), "Could not capture viewport")
                # Sample the GPU result; the sky must show through near the
                # top edge while the content and scrollbar gutter stay red.
                sx, sy = image.width() / window.width(), image.height() / window.height()
                def pixel(x, y):
                    return image.pixelColor(int(x * sx), int(y * sy))
                self.assertLess(pixel(80, 2).red(), 100)
                self.assertGreater(pixel(80, 14).red(), 60)
                self.assertLess(pixel(80, 14).red(), 200)
                self.assertGreater(pixel(80, 60).red(), 220)
                self.assertGreater(pixel(232, 2).red(), 220)
                self.assertLess(pixel(80, 177).red(), 100)
            elif os.environ.get("QT_QUICK_BACKEND") == "software":
                self.assertFalse(fade.property("active"))
            scroll.setProperty("contentY", 360.0)
            QTest.qWait(20)
            self.assertAlmostEqual(fade.property("bottomStrength"), 0)
            scroll.setProperty("contentHeight", 90.0)
            scroll.setProperty("contentY", 0.0)
            QTest.qWait(30)
            self.assertFalse(fade.property("active"))
            self.assertEqual(fade.property("topStrength"), 0)
            self.assertEqual(fade.property("bottomStrength"), 0)
            window.resize(320, 220)
            QTest.qWait(30)
            self.assertEqual(fade.property("width"), 320)
        finally:
            window.close()
            app.processEvents()


if __name__ == "__main__":
    unittest.main(verbosity=2)
