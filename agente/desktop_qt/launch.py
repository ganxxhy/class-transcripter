"""Native desktop launcher, single-instance routing and packaged smoke test."""
import os
import sys
from pathlib import Path
from hashlib import sha256


def requested_page(args):
    if "--hub" in args or "--panel" in args:
        return "Horario" if "calendario" in args else "Clases"
    if "--editar-horario" in args:
        return "Horario"
    if "--resumenes" in args:
        return "ai"
    if "--asistente" in args:
        return "profile"
    return "Inicio"


def run(args):
    data_dir = Path(os.environ["AGENTE_CLASES_DATOS"]) if os.environ.get("AGENTE_CLASES_DATOS") else None
    page = requested_page(args)
    smoke = "--smoke-qt" in args
    if smoke and (os.environ.get("ESTUDIO_QT_SMOKE") != "1" or data_dir is None):
        raise RuntimeError("Smoke mode requires an isolated data directory and ESTUDIO_QT_SMOKE=1")
    try:
        from PySide6.QtCore import QUrl, QTimer
        from PySide6.QtNetwork import QLocalServer, QLocalSocket
        from PySide6.QtGui import QFont, QFontDatabase, QIcon
        from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine
        from shiboken6 import delete
        from PySide6.QtQuickControls2 import QQuickStyle
        from PySide6.QtWidgets import QApplication, QMessageBox
    except ImportError as exc:
        raise SystemExit("Install dependencies: python -m pip install -r agente/requirements.txt") from exc

    QQuickStyle.setStyle("Basic")
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Estudio")
    app.setOrganizationName("Estudio")
    app.setQuitOnLastWindowClosed(False)
    root = Path(__file__).resolve().parents[1]
    qml_root = root / "desktop_qt"
    icon = QIcon(str(qml_root / "icons" / "sun.svg"))
    app.setWindowIcon(icon)
    fonts = {}
    missing_fonts = []
    for key, filename, fallback in (("uiFont", "Figtree.ttf", "Segoe UI" if sys.platform == "win32" else "Sans Serif"),
                                    ("displayFont", "BricolageGrotesque.ttf", "Segoe UI" if sys.platform == "win32" else "Sans Serif"),
                                    ("monoFont", "JetBrainsMono.ttf", "Monospace")):
        font_id = QFontDatabase.addApplicationFont(str(root / "fonts" / filename))
        families = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
        if not families:
            missing_fonts.append(filename)
        fonts[key] = families[0] if families else fallback
    app.setFont(QFont(fonts["uiFont"], 10))

    from nucleo import config
    if data_dir is not None:
        config.RUTA_PUNTERO = str(data_dir / ".agente-clases.json")
    from infrastructure.file_lock import try_file_lock
    from infrastructure.chatgpt import SESSION
    from device_choices import DEVICE_CHOICES
    from recording_service import RecordingService
    from desktop_qt.controller import DesktopController
    from desktop_qt.icon_provider import IconProvider
    from desktop_qt import desktop_integration
    from desktop_qt.desktop_runtime import DesktopRuntime

    name = "Estudio-" + sha256(str(Path(config.RUTA_DATOS).resolve()).encode()).hexdigest()[:32]
    with try_file_lock(os.path.join(config.RUTA_DATOS, ".recording.lock")) as acquired:
        if not acquired:
            socket = QLocalSocket()
            socket.connectToServer(name)
            if socket.waitForConnected(1500):
                socket.write(page.encode("utf-8") + b"\n")
                socket.flush()
                socket.waitForBytesWritten(1500)
                socket.disconnectFromServer()
                return 0
            QMessageBox.information(None, "Estudio", "Ya hay una instancia de Estudio abierta.")
            return 1
        first_run = not config.existe()
        registration = desktop_integration.LoginRegistration(root / "app.py", data_dir)
        if smoke:
            # Also exercise the actual bundled first-run QML, with no microphone,
            # downloads, login registration, or changes to the isolated config.
            from desktop_qt.setup_wizard import SetupController, create_setup_window
            wizard = SetupController(config, registration, SESSION, existing=not first_run)
            wizard_engine = None
            try:
                wizard_engine, wizard_window, wizard_warnings = create_setup_window(wizard, fonts)
                for step in range(9):
                    wizard.show_step(step)
                    app.processEvents()
                if wizard_warnings or not wizard_window.isVisible():
                    raise RuntimeError("Setup QML smoke failed: " + "\n".join(wizard_warnings))
                wizard_window.hide()
            finally:
                wizard.shutdown()
                if wizard_engine is not None:
                    delete(wizard_engine)
        if not smoke and (first_run or "--setup" in args):
            from desktop_qt.setup_wizard import run_setup
            completed = run_setup(config, registration, SESSION, existing=not first_run, fonts=fonts)
            if first_run and not completed:
                return 0

        if not smoke:
            config.escribir_puntero()
            if first_run:
                if sys.platform.startswith("linux") and data_dir is None:
                    import linux_desktop
                    linux_desktop.install(autostart=False)
                    import registrar_mcp
                    registrar_mcp.registrar(log=lambda *_: None)
            if sys.platform.startswith("linux") and data_dir is None:
                import linux_desktop
                linux_desktop.refresh_if_stale()
        session = RecordingService()
        controller = DesktopController(session, config, SESSION, device_choices=DEVICE_CHOICES,
                                       login_registration=registration)
        engine = QQmlApplicationEngine()
        engine.addImageProvider("jornada-icons", IconProvider())
        desktop = None
        server = QLocalServer()
        sockets = set()
        try:
            QQmlEngine.setObjectOwnership(controller, QQmlEngine.ObjectOwnership.CppOwnership)
            engine.rootContext().setContextProperty("backend", controller)
            for key, value in fonts.items():
                engine.rootContext().setContextProperty(key, value)
            warnings = []
            engine.warnings.connect(lambda errors: warnings.extend(e.toString() for e in errors))
            engine.load(QUrl.fromLocalFile(str(qml_root / "Main.qml")))
            if not engine.rootObjects():
                return 2
            window = engine.rootObjects()[0]
            from desktop_qt.title_bar import bind_title_bar
            bind_title_bar(window, controller)
            if smoke:
                # Load the actual packaged UI, assets and Qt platform plugin; do not download models.
                if missing_fonts:
                    raise RuntimeError("Bundled fonts missing or invalid: " + ", ".join(missing_fonts))
                if icon.isNull():
                    raise RuntimeError("Bundled icon missing")
                def finish_smoke():
                    if warnings:
                        (data_dir / "qt-smoke-errors.txt").write_text("\n".join(warnings), encoding="utf-8")
                        app.exit(3)
                        return
                    if not window.isVisible():
                        app.exit(3)
                        return
                    (data_dir / "qt-smoke.ok").write_text("ok", encoding="utf-8")
                    app.quit()
                QTimer.singleShot(800, finish_smoke)
                return app.exec()
            desktop = DesktopRuntime(app, window, controller, icon)
            def route(value):
                if value not in ("Inicio", "Clases", "Horario", "profile", "ai"):
                    return
                desktop.restore()
                if value in ("profile", "ai"):
                    window.openSettings(value)
                else:
                    window.desktopAction(value)
            def incoming():
                while server.hasPendingConnections():
                    sock = server.nextPendingConnection()
                    sockets.add(sock)
                    def receive(s=sock):
                        if s.canReadLine():
                            raw = bytes(s.readLine(128)).strip()
                            route(raw.decode("utf-8", errors="replace"))
                            s.disconnectFromServer()
                    sock.readyRead.connect(receive)
                    sock.disconnected.connect(lambda s=sock: (sockets.discard(s), s.deleteLater()))
                    receive()
            QLocalServer.removeServer(name)
            server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
            if not server.listen(name):
                session.log("No se pudo habilitar la activación de la instancia existente.")
            server.newConnection.connect(incoming)
            if not first_run and ("--desktop-autostart" in args or "--inicio" in args):
                desktop.startup()
            elif page != "Inicio":
                QTimer.singleShot(0, lambda: route(page))
            def quit_window():
                window.setProperty("allowClose", True)
                window.close()
                app.quit()
            controller.quitReady.connect(quit_window)
            controller.start()
            code = app.exec()
            return 75 if controller.update_after_exit else 76 if controller.setup_after_exit else code
        finally:
            server.close()
            if desktop is not None:
                desktop.shutdown()
            try:
                controller.shutdown()
            finally:
                delete(engine)


def migrate_sqlite():
    from PySide6.QtWidgets import QApplication, QMessageBox
    from infrastructure.storage_activation import activate_sqlite
    from infrastructure.file_lock import try_file_lock
    from nucleo.config import RUTA_DATOS
    app = QApplication.instance() or QApplication([])
    with try_file_lock(os.path.join(RUTA_DATOS, ".recording.lock")) as acquired:
        if not acquired:
            QMessageBox.warning(None, "Migrar a SQLite", "Cierra Estudio antes de continuar.")
            return 1
        if QMessageBox.question(None, "Migrar a SQLite", "Cierra Claude y el servidor MCP. Los archivos JSON originales se conservarán. ¿Continuar?") == QMessageBox.StandardButton.Yes:
            try:
                database = activate_sqlite(RUTA_DATOS, offline_confirmed=True)
                QMessageBox.information(None, "Migrar a SQLite", f"Migración verificada: {database}")
            except Exception as error:
                QMessageBox.critical(None, "Migrar a SQLite", str(error))
                return 1
    return 0
