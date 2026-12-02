"""Native microphone test. The stream is discarded, never saved or transcribed."""
from estudio.infrastructure.audio_meter import MeteredAudioInput


def run_microphone_test(selection):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QProgressBar, QPushButton
    dialog = QDialog()
    dialog.setWindowTitle("Estudio · Probar micrófono")
    dialog.resize(450, 160)
    layout = QVBoxLayout(dialog)
    label = QLabel("Habla para comprobar la entrada. El audio de la prueba no se guarda.")
    label.setWordWrap(True)
    layout.addWidget(label)
    meter = QProgressBar()
    meter.setRange(0, 100)
    layout.addWidget(meter)
    close = QPushButton("Terminar prueba")
    close.clicked.connect(dialog.accept)
    layout.addWidget(close)
    adapter = MeteredAudioInput()
    stream, name = adapter.open(selection, lambda *_: None, lambda *_: None)
    label.setText("Entrada: " + name + "\nHabla para comprobar el nivel. No se guarda ni transcribe audio.")
    timer = QTimer(dialog)
    timer.setInterval(33)
    timer.timeout.connect(lambda: meter.setValue(round(adapter.level()*100)))
    try:
        timer.start()
        dialog.exec()
    finally:
        timer.stop()
        try:
            stream.stop()
        finally:
            stream.close()
