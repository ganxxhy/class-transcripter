"""Native updater window; the recording process must be closed before installation."""
import os
import subprocess
import sys
from pathlib import Path
from estudio.paths import source_command


def clean_environment():
    env = os.environ.copy()
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
    elif getattr(sys, "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)
    return env


def launch_app(*args):
    command = [os.environ.get("APPIMAGE", sys.executable)] if getattr(sys, "frozen", False) else source_command()
    return subprocess.Popen(command + list(args), env=clean_environment())


def show_update(info, mode):
    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QProgressBar, QVBoxLayout, QHBoxLayout, QPlainTextEdit, QMessageBox
    from PySide6.QtGui import QIcon
    from estudio.infrastructure.storage.file_lock import try_file_lock
    from estudio.config import settings as config
    from estudio.infrastructure.system.updates import UpdateJob, VERSION
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("Estudio")
    app.setWindowIcon(QIcon(str(Path(__file__).parent / "icons" / "sun.svg")))
    relaunch = None
    # Keep the lock until the download and installer handoff are complete. No
    # recorder can start while an update is in progress.
    with try_file_lock(os.path.join(config.RUTA_DATOS, ".recording.lock")) as acquired:
        if not acquired:
            QMessageBox.information(None, "Estudio", "Abre Ajustes en Estudio para actualizar. La aplicación está en uso.")
            return True
        job = UpdateJob(info, mode)
        class UpdateDialog(QDialog):
            def reject(self):
                if job.progreso()["estado"] not in ("descargando", "instalando"):
                    super().reject()

            def closeEvent(self, event):
                if job.progreso()["estado"] in ("descargando", "instalando"):
                    event.ignore()
                else:
                    super().closeEvent(event)
        dialog = UpdateDialog()
        dialog.setWindowTitle("Estudio · Actualización" if mode == "aviso" else "Estudio · Novedades")
        dialog.resize(640, 430)
        layout = QVBoxLayout(dialog)
        title = QLabel(f"Estudio {info['version']}" + (f" · versión instalada {VERSION}" if mode == "aviso" else ""))
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setStyleSheet("font-size: 19px; font-weight: 600")
        layout.addWidget(title)
        notes = QPlainTextEdit()
        notes.setReadOnly(True)
        notes.setPlainText(info.get("notas") or "No hay notas de versión disponibles.")
        layout.addWidget(notes)
        status = QLabel("")
        status.setTextFormat(Qt.TextFormat.PlainText)
        status.setWordWrap(True)
        layout.addWidget(status)
        progress = QProgressBar()
        progress.hide()
        layout.addWidget(progress)
        buttons = QHBoxLayout()
        web = QPushButton("Ver en GitHub")
        web.clicked.connect(job.abrir_web)
        buttons.addWidget(web)
        buttons.addStretch(1)
        later = QPushButton("Ahora no" if mode == "aviso" else "Cerrar")
        later.clicked.connect(dialog.reject)
        buttons.addWidget(later)
        skip = QPushButton("Saltar esta versión")
        skip.clicked.connect(lambda: (job.saltar(), dialog.reject()))
        install = QPushButton("Actualizar")
        install.clicked.connect(lambda: job.actualizar())
        if mode == "aviso":
            buttons.addWidget(skip)
            buttons.addWidget(install)
        layout.addLayout(buttons)
        timer = QTimer(dialog)
        timer.setInterval(150)
        def refresh():
            state = job.progreso()
            phase = state["estado"]
            busy = phase in ("descargando", "instalando")
            later.setEnabled(not busy)
            skip.setEnabled(not busy)
            install.setEnabled(not busy)
            progress.setVisible(busy)
            if busy:
                total = state.get("total", 0)
                progress.setRange(0, 100 if total else 0)
                if total:
                    progress.setValue(min(100, int(100 * state["hecho"] / total)))
                status.setText("Descargando actualización…" if phase == "descargando" else "Instalando actualización…")
            elif phase == "error":
                status.setText(state.get("error", "No se pudo actualizar."))
            elif phase == "listo":
                dialog.accept()
        timer.timeout.connect(refresh)
        timer.start()
        dialog.exec()
        timer.stop()
        relaunch = job.relaunch_path
        completed = job.progreso()["estado"] == "listo"
    # Linux must release the recorder lock before launching the new AppImage.
    if relaunch:
        subprocess.Popen([relaunch], env=clean_environment(), start_new_session=True)
    elif "--reopen-after-update" in sys.argv and not completed and mode == "aviso":
        launch_app()
    return True
