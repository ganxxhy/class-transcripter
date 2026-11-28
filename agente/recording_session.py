"""Shared recording lifecycle, independent of graphical toolkits."""
from datetime import datetime
import os
from bootstrap import build_motor, build_repository
from nucleo import resumen
from nucleo.config import RUTA_DATOS, cargar, resumen_en_pc


class RecordingSession:
    def initialize_session(self):
        self.cfg = cargar()
        self.logs = []
        self.repository = build_repository()
        self.motor = build_motor(log=self.log, repository=self.repository)

    def prepare_session(self):
        self._recuperar()
        self.motor.precargar()
        self.motor.guardar_estado()

    def finish_session(self):
        self.motor.activo = False
        self.motor.guardar_estado()
        if self.motor.transcribiendo():
            self.motor._hilo_trans.join(timeout=60)

    def log(self, msg):
        linea = f"{datetime.now():%H:%M:%S}  {msg}"
        self.logs = (self.logs + [linea])[-200:]
        try:
            with open(os.path.join(RUTA_DATOS, "agente.log"), "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%Y-%m-%d} {linea}\n")
        except Exception:
            pass

    def _recuperar(self):
        """Recover orphaned classes and schedule pending summaries."""
        for cid in self.repository.clases_abiertas_huerfanas():
            self.repository.cerrar(cid)
            self.log(f"Recuperada clase sin cerrar: {cid}")
        if resumen_en_pc(self.cfg):
            for cid in resumen.pendientes(repositorio=self.repository):
                resumen.en_segundo_plano(cid, self.log, repositorio=self.repository)

