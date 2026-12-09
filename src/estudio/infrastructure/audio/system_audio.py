"""System output capture backend, isolated from transcription and Qt.

SoundCard uses WASAPI loopback on Windows and PulseAudio monitor sources
(including PipeWire's PulseAudio compatibility server) on Linux.
"""
import threading
import numpy as np


class SystemAudioInput:
    def open(self, selection, callback, log):
        import soundcard as sc

        speaker = sc.default_speaker()
        if speaker is None:
            raise RuntimeError("No hay una salida de audio predeterminada.")
        microphone = sc.get_microphone(speaker.id, include_loopback=True)
        if not microphone.isloopback:
            raise RuntimeError("No se encuentra una fuente de audio del sistema.")
        stream = _SystemStream(microphone, callback, log)
        stream.start()
        return stream, speaker.name


class _SystemStream:
    rate = 48000
    frames = 1200

    def __init__(self, microphone, callback, log):
        self.microphone = microphone
        self.callback = callback
        self.log = log
        self.stopped = threading.Event()
        self.ready = threading.Event()
        self.error = None
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()
        if not self.ready.wait(5):
            self.stopped.set()
            raise RuntimeError("La captura del audio del sistema no responde.")
        if self.error is not None:
            raise RuntimeError("No se pudo abrir el audio del sistema.") from self.error

    def _run(self):
        try:
            # Capture all available channels; WASAPI mono capture is unreliable.
            with self.microphone.recorder(samplerate=self.rate, blocksize=self.frames) as recorder:
                self.ready.set()
                while not self.stopped.is_set():
                    block = recorder.record(numframes=self.frames)
                    if self.stopped.is_set():
                        break
                    mono = np.asarray(block, dtype=np.float32).mean(axis=1)
                    self.callback(self.rate, mono)
        except Exception as exc:
            self.error = exc
            self.log(f"Error capturando audio del sistema: {exc}")
        finally:
            self.ready.set()

    def stop(self):
        self.stopped.set()
        self.thread.join(timeout=5)
        if self.thread.is_alive():
            raise RuntimeError("La captura del audio del sistema no se ha detenido.")

    def close(self):
        self.stop()
