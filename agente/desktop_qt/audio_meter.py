"""Qt-only capture adapter: fast real RMS meter, original 250 ms engine batches."""
import time
import numpy as np

METER_INTERVAL = .025
ENGINE_INTERVAL = .25


class AudioBatcher:
    def __init__(self, rate, callback, meter_interval=METER_INTERVAL, engine_interval=ENGINE_INTERVAL):
        self.rate = rate
        self.callback = callback
        self.meter_interval = meter_interval
        self.buffer = np.empty(max(1, int(rate * engine_interval)), dtype=np.float32)
        self.used = 0
        self.sample = (0.0, 0.0)

    def feed(self, block):
        # Same RMS scale as the recording engine, but from the 25 ms input.
        if len(block):
            value = float(np.sqrt(np.dot(block, block) / len(block)) * 12)
            self.sample = (time.monotonic(), min(1.0, max(0.0, value)))
        offset = 0
        while offset < len(block):
            count = min(len(block) - offset, len(self.buffer) - self.used)
            self.buffer[self.used:self.used + count] = block[offset:offset + count]
            self.used += count
            offset += count
            if self.used == len(self.buffer):
                self.flush()

    def flush(self):
        if self.used:
            chunk = self.buffer[:self.used].copy()
            self.used = 0
            self.callback(self.rate, chunk)

    def level(self, now=None):
        timestamp, value = self.sample
        return value if (time.monotonic() if now is None else now) - timestamp <= max(.20, 2 * self.meter_interval) else 0.0


class _Stream:
    def __init__(self, stream, batcher):
        self.stream, self.batcher = stream, batcher

    @property
    def error(self):
        return getattr(self.stream, "error", None)

    def stop(self):
        self.stream.stop()
        # PortAudio has stopped calling us; flush the last partial batch once.
        self.batcher.flush()
        self.batcher.sample = (0., 0.)

    def close(self):
        self.stream.close()
        self.batcher.flush()
        self.batcher.sample = (0., 0.)


class MeteredAudioInput:
    def __init__(self, *, engine_interval=ENGINE_INTERVAL):
        self._batcher = None
        self.engine_interval = engine_interval

    def level(self):
        return self._batcher.level() if self._batcher else 0.0

    @property
    def meter_interval_ms(self):
        return round(self._batcher.meter_interval * 1000) if self._batcher else 0

    def open(self, selection, callback, log):
        if isinstance(selection, dict):
            if selection.get("source") not in ("system", "both"):
                raise ValueError("Fuente de audio no válida.")
            from infrastructure.system_audio import SystemAudioInput
            if selection["source"] == "both":
                from infrastructure.dual_audio import DualInput, RATE
                batcher = AudioBatcher(RATE, callback)
                stream, name = DualInput(MeteredAudioInput(engine_interval=METER_INTERVAL), SystemAudioInput()).open(
                    selection.get("microphone"), lambda rate, data: batcher.feed(data), log)
                self._batcher = batcher
                return _Stream(stream, batcher), "Micrófono + sistema · " + name
            batcher = AudioBatcher(48000, callback)
            stream, name = SystemAudioInput().open(None, lambda rate, data: batcher.feed(data), log)
            self._batcher = batcher
            return _Stream(stream, batcher), "Audio del sistema · " + name
        import sounddevice as sd
        from infrastructure.audio import buscar_microfono
        device = buscar_microfono(selection, log)
        info = sd.query_devices(device, "input")
        rate = int(info["default_samplerate"])
        def on_audio(data, frames, timing, status):
            batcher.feed(data[:, 0])

        # Some Windows drivers cannot accept a short fixed block size. Fall
        # back to the original 250 ms path rather than losing recording.
        stream = None
        for interval in (METER_INTERVAL, ENGINE_INTERVAL):
            batcher = AudioBatcher(rate, callback, interval, self.engine_interval)
            try:
                stream = sd.InputStream(device=device, channels=1, samplerate=rate, dtype="float32",
                                        blocksize=max(1, round(rate * interval)), callback=on_audio)
                stream.start()
            except Exception as exc:
                if stream is not None:
                    stream.close()
                    stream = None
                if interval == ENGINE_INTERVAL:
                    raise
                log(f"El micrófono no admite bloques rápidos; se usa el medidor estándar: {exc}")
                continue
            break
        self._batcher = batcher
        return _Stream(stream, batcher), info["name"] + ("" if device is not None else " (predeterminado)")
