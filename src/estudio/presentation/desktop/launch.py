"""Native desktop launcher, single-instance routing and packaged smoke test."""
import os
import sys
from pathlib import Path
from estudio.paths import desktop_script
from estudio.runtime_contract import SETUP_RESTART_EXIT_CODE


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


def activation_request(args):
    page = requested_page(args)
    if page != "Inicio":
        return page
    if "--desktop-autostart" in args or "--inicio" in args:
        return "autostart"
    return "restore"


def run(args):
    data_dir = Path(os.environ["AGENTE_CLASES_DATOS"]) if os.environ.get("AGENTE_CLASES_DATOS") else None
    request = activation_request(args)
    smoke = "--smoke-qt" in args
    if smoke and (os.environ.get("ESTUDIO_QT_SMOKE") != "1" or data_dir is None):
        raise RuntimeError("Smoke mode requires an isolated data directory and ESTUDIO_QT_SMOKE=1")
    try:
        from PySide6.QtQuickControls2 import QQuickStyle
        from PySide6.QtWidgets import QApplication, QMessageBox
    except ImportError as exc:
        raise SystemExit("Install dependencies: python -m pip install -e .") from exc

    QQuickStyle.setStyle("Basic")
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Estudio")
    app.setOrganizationName("Estudio")
    app.setQuitOnLastWindowClosed(False)
    from estudio.config import settings as config
    from estudio.infrastructure.storage.file_lock import try_file_lock
    from estudio.presentation.desktop.single_instance import ActivationRouter, ActivationServer, endpoint_name, forward_activation
    if data_dir is not None:
        config.RUTA_PUNTERO = str(data_dir / ".agente-clases.json")
    name = endpoint_name(config.RUTA_DATOS)
    lock_path = os.path.join(config.RUTA_DATOS, ".recording.lock")
    # Retry lock acquisition once if the original instance exited during activation.
    for attempt in range(2):
        with try_file_lock(lock_path) as acquired:
            if acquired:
                router = ActivationRouter()
                if request not in ("restore", "autostart"):
                    router.request(request)
                server = ActivationServer(name, router)
                try:
                    return _run_primary(app, args, data_dir, smoke, config, router)
                finally:
                    server.close()
        if smoke:
            raise RuntimeError("Smoke mode requires an unused isolated data directory")
        if forward_activation(name, request, timeout=15 if attempt == 0 else 2):
            return 0
    if request != "autostart":
        QMessageBox.information(None, "Estudio", "Estudio ya está abierto, pero no responde todavía. Vuelve a intentarlo en unos segundos.")
    return 1


def _run_primary(app, args, data_dir, smoke, config, router):
    from PySide6.QtCore import QUrl, QTimer
    from PySide6.QtGui import QFont, QFontDatabase, QIcon
    from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine
    from shiboken6 import delete
    from estudio.paths import PACKAGE_ROOT
    root = PACKAGE_ROOT
    qml_root = Path(__file__).resolve().parent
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

    from estudio.infrastructure.providers.chatgpt import SESSION
    from estudio.device_choices import DEVICE_CHOICES
    from estudio.bootstrap import build_recording_service
    from estudio.presentation.desktop.controller import DesktopController
    from estudio.presentation.desktop.icon_provider import IconProvider
    from estudio.infrastructure.system.login_registration import LoginRegistration
    from estudio.presentation.desktop.desktop_runtime import DesktopRuntime

    first_run = not config.existe()
    registration = LoginRegistration(desktop_script(), data_dir)
    if smoke:
        # Also exercise the actual bundled first-run QML, with no microphone,
        # downloads, login registration, or changes to the isolated config.
        from estudio.presentation.desktop.setup_wizard import SetupController, create_setup_window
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
        from estudio.presentation.desktop.setup_wizard import run_setup
        completed = run_setup(config, registration, SESSION, existing=not first_run, fonts=fonts, activation_router=router)
        if first_run and not completed:
            return 0

    if not smoke:
        config.escribir_puntero()
        if first_run:
            if sys.platform.startswith("linux") and data_dir is None:
                from estudio.infrastructure.system import linux_desktop
                linux_desktop.install(autostart=False)
        if sys.platform.startswith("linux") and data_dir is None:
            from estudio.infrastructure.system import linux_desktop
            linux_desktop.refresh_if_stale()
    session = build_recording_service()
    controller = DesktopController(session, config, SESSION, device_choices=DEVICE_CHOICES,
                                   login_registration=registration)
    engine = QQmlApplicationEngine()
    engine.addImageProvider("jornada-icons", IconProvider())
    desktop = None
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
        from estudio.presentation.desktop.title_bar import bind_title_bar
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
            desktop.restore()
            if value in ("profile", "ai"):
                window.openSettings(value)
            elif value != "restore":
                window.desktopAction(value)
        if not first_run and ("--desktop-autostart" in args or "--inicio" in args):
            desktop.startup()
        def quit_window():
            window.setProperty("allowClose", True)
            window.close()
            app.quit()
        controller.quitReady.connect(quit_window)
        controller.start()
        router.attach_main(route)
        code = app.exec()
        return 75 if controller.update_after_exit else SETUP_RESTART_EXIT_CODE if controller.setup_after_exit else code
    finally:
        router.detach_main()
        if desktop is not None:
            desktop.shutdown()
        try:
            controller.shutdown()
        finally:
            delete(engine)


def migrate_sqlite():
    from PySide6.QtWidgets import QApplication, QMessageBox
    from estudio.infrastructure.storage.storage_activation import activate_sqlite
    from estudio.infrastructure.storage.file_lock import try_file_lock
    from estudio.config.settings import RUTA_DATOS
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
