"""Bounded dual-input mixer. System output is the master sample clock."""
import threading
import numpy as np

RATE = 16000
MAX_BUFFER = RATE
TARGET_BUFFER = RATE // 10


class DualInput:
    def __init__(self, microphone, system):
        self.microphone = microphone
        self.system = system

    def open(self, selection, callback, log):
        mixer = Mixer(callback)
        mic, mic_name = self.microphone.open(selection, mixer.feed_microphone, log)
        try:
            system, system_name = self.system.open(None, mixer.feed_system, log)
        except Exception:
            try:
                mic.stop()
            finally:
                mic.close()
            raise
        return DualStream(mic, system), f"{mic_name} + {system_name}"


def resample(rate, data):
    data = np.asarray(data, dtype=np.float32)
    if rate == RATE or not len(data):
        return data
    count = round(len(data) * RATE / rate)
    return np.interp(np.arange(count) * rate / RATE, np.arange(len(data)), data).astype(np.float32)


class Mixer:
    def __init__(self, callback):
        self.callback = callback
        self.lock = threading.Lock()
        self.pending = np.empty(0, dtype=np.float32)
        self.primed = False
        self.discarded_samples = 0
        self.missing_samples = 0

    def feed_microphone(self, rate, data):
        block = resample(rate, data)
        with self.lock:
            self.discarded_samples += max(0, len(self.pending) + len(block) - MAX_BUFFER)
            self.pending = np.concatenate((self.pending, block))[-MAX_BUFFER:]

    def feed_system(self, rate, data):
        block = resample(rate, data)
        with self.lock:
            # Allow a small jitter reserve before consuming microphone samples.
            if not self.primed and len(self.pending) >= TARGET_BUFFER:
                self.primed = True
            count = min(len(block), len(self.pending)) if self.primed else 0
            if self.primed and count < len(block):
                self.primed = False
            self.missing_samples += len(block) - count
            mic = self.pending[:count]
            self.pending = self.pending[count:]
        mixed = block.copy()
        mixed[:count] += mic
        self.callback(RATE, np.clip(mixed, -1, 1))


class DualStream:
    def __init__(self, microphone, system):
        self.microphone = microphone
        self.system = system

    @property
    def error(self):
        return getattr(self.system, "error", None) or getattr(self.microphone, "error", None)

    def stop(self):
        try:
            self.system.stop()
        finally:
            self.microphone.stop()

    def close(self):
        try:
            self.system.close()
        finally:
            self.microphone.close()
