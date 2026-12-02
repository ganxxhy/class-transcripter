"""Per-data-directory desktop activation; the recording lock remains authoritative.

Only the lock owner may listen/remove a stale endpoint. The secondary process
never starts a recording service or writes the configuration.
"""
import os
import time
from hashlib import sha256
from pathlib import Path


PAGES = frozenset(("Inicio", "Clases", "Horario", "profile", "ai"))
REQUESTS = PAGES | {"restore", "autostart"}
MAX_FRAME = 128


def endpoint_name(directory):
    canonical = os.path.normcase(str(Path(directory).resolve()))
    return "Estudio-" + sha256(canonical.encode()).hexdigest()[:32]


class ActivationRouter:
    """Keep the most recent explicit destination through setup/startup.

    Plain launches only restore the window; they never replace that destination.
    An automatic login launch does not bring an already open window to the front.
    """
    def __init__(self):
        self._pending = False
        self._destination = None
        self._setup = None
        self._main = None

    def request(self, value):
        if value not in REQUESTS:
            return False
        if value == "autostart":
            return True
        if self._main is not None:
            self._main(value)
        else:
            self._pending = True
            if value in PAGES:
                self._destination = value
            if self._setup is not None:
                self._setup()
        return True

    def attach_setup(self, restore):
        self._setup = restore
        if self._pending:
            restore()

    def detach_setup(self):
        self._setup = None

    def attach_main(self, route):
        self.detach_setup()
        self._main = route
        if self._pending:
            destination = self._destination or "restore"
            self._pending = False
            self._destination = None
            route(destination)

    def detach_main(self):
        self._main = None


def restore_window(window):
    from PySide6.QtGui import QWindow
    if not window.isVisible() or window.visibility() == QWindow.Visibility.Minimized:
        window.showNormal()
    window.raise_()
    window.requestActivate()


def _grant_foreground(pid):
    """On Windows a foreground launcher may grant activation to its peer.

    This is best effort; the OS can refuse. Never grant permission to all PIDs.
    """
    if os.name == "nt" and 0 < pid < 2**32 - 1:
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(pid)


class ActivationServer:
    def __init__(self, name, router):
        from PySide6.QtCore import QTimer
        from PySide6.QtNetwork import QLocalServer
        self._timer_class = QTimer
        self._router = router
        self._server = QLocalServer()
        self._sockets = set()
        # Called only while holding the same recording lock as the old launcher.
        QLocalServer.removeServer(name)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not self._server.listen(name):
            raise RuntimeError("No se pudo habilitar la instancia única de Estudio: " + self._server.errorString())
        self._server.newConnection.connect(self._incoming)

    def _incoming(self):
        while self._server.hasPendingConnections():
            sock = self._server.nextPendingConnection()
            self._sockets.add(sock)
            sock.setReadBufferSize(MAX_FRAME)
            timer = self._timer_class(sock)
            timer.setSingleShot(True)
            # A socket returned by nextPendingConnection is created by Qt.
            # Connecting directly to its bound C++ abort() can make PySide
            # attempt to register a dynamic slot on a wrapper it does not own.
            def expire(s=sock):
                if s in self._sockets:
                    s.abort()

            def release(s=sock, timeout=timer):
                if s not in self._sockets:
                    return
                timeout.stop()
                self._sockets.discard(s)
                s.deleteLater()

            timer.timeout.connect(expire)
            timer.start(5000)

            def receive(s=sock, timeout=timer):
                if s not in self._sockets:
                    return
                if s.canReadLine():
                    raw = bytes(s.readLine(MAX_FRAME)).rstrip(b"\r\n")
                    timeout.stop()
                    accepted = self._router.request(raw.decode("ascii", errors="replace"))
                    s.write(b"OK\n" if accepted else b"ERROR\n")
                    s.flush()
                    s.disconnectFromServer()
                elif s.bytesAvailable() >= MAX_FRAME:
                    s.abort()

            sock.disconnected.connect(release)
            sock.readyRead.connect(receive)
            sock.write(f"PID {os.getpid()}\n".encode("ascii"))
            sock.flush()
            receive()

    def close(self):
        self._server.close()
        for sock in tuple(self._sockets):
            sock.abort()
        self._sockets.clear()


def _read_line(socket, deadline):
    while not socket.canReadLine():
        if socket.bytesAvailable() >= MAX_FRAME:
            return b""
        remaining = int((deadline - time.monotonic()) * 1000)
        if remaining <= 0 or not socket.waitForReadyRead(remaining):
            if not socket.canReadLine():
                return b""
    return bytes(socket.readLine(MAX_FRAME)).rstrip(b"\r\n")


def forward_activation(name, request, timeout=15.0):
    """Wait for a starting primary and require an acknowledgement, not just a write."""
    from PySide6.QtNetwork import QLocalSocket
    if request not in REQUESTS:
        raise ValueError("Invalid desktop activation request")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        socket = QLocalSocket()
        socket.setReadBufferSize(MAX_FRAME)
        try:
            socket.connectToServer(name)
            remaining = max(1, int((deadline - time.monotonic()) * 1000))
            if not socket.waitForConnected(min(250, remaining)):
                continue
            greeting = _read_line(socket, deadline)
            if not greeting.startswith(b"PID "):
                continue
            try:
                _grant_foreground(int(greeting[4:]))
            except (ValueError, OSError):
                pass
            socket.write(request.encode("ascii") + b"\n")
            socket.flush()
            if socket.bytesToWrite() and not socket.waitForBytesWritten(max(1, int((deadline - time.monotonic()) * 1000))):
                continue
            # Requests are idempotent (restore or select a page). An ACK means
            # accepted/queued, not that the window manager granted foreground focus.
            if _read_line(socket, deadline) == b"OK":
                return True
        finally:
            socket.abort()
            # Prevent a busy loop while the first process has not started listening.
            remaining = deadline - time.monotonic()
            if remaining > 0:
                time.sleep(min(0.05, remaining))
    return False
