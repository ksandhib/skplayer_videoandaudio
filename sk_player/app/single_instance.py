"""Single-instance IPC server/client via QLocalServer and QLocalSocket."""

from __future__ import annotations

import json
from typing import Dict, List

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from sk_player.core.logging_service import get_logger

logger = get_logger("sk_player.app.single_instance")

SERVER_NAME = "sk_player_single_instance_v1"


class SingleInstanceManager(QObject):
    """Coordinates single-instance launching and forwards file/CLI arguments over IPC."""

    arguments_received = Signal(dict)

    def __init__(self, server_name: str = SERVER_NAME, parent=None) -> None:
        super().__init__(parent)
        self.server_name = server_name
        self._server: QLocalServer | None = None
        self._buffers: Dict[int, bytearray] = {}

    def start_server(self) -> bool:
        """Start listening for secondary SK Player instances. Returns True if primary."""
        # Probe whether an active instance is already listening
        probe = QLocalSocket()
        probe.connectToServer(self.server_name)
        if probe.waitForConnected(150):
            probe.disconnectFromServer()
            return False

        QLocalServer.removeServer(self.server_name)
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._on_new_connection)
        if not self._server.listen(self.server_name):
            logger.warning("Failed to listen on single-instance server %s: %s", self.server_name, self._server.errorString())
            return False
        return True

    def send_arguments(self, paths: List[str], enqueue: bool = False, timeout_ms: int = 800) -> bool:
        """Send paths and flags to the already-running primary instance."""
        sock = QLocalSocket()
        sock.connectToServer(self.server_name)
        if not sock.waitForConnected(timeout_ms):
            return False
        payload = json.dumps({"paths": list(paths), "enqueue": bool(enqueue)}).encode("utf-8") + b"\n"
        sock.write(payload)
        sock.flush()
        sock.waitForBytesWritten(timeout_ms)
        sock.disconnectFromServer()
        if sock.state() != QLocalSocket.UnconnectedState:
            sock.waitForDisconnected(250)
        return True

    def _on_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            client = self._server.nextPendingConnection()
            if client is None:
                continue
            key = id(client)
            self._buffers[key] = bytearray()
            client.readyRead.connect(lambda c=client, k=key: self._on_ready_read(c, k))
            client.disconnected.connect(lambda c=client, k=key: self._on_disconnected(c, k))

    def _on_ready_read(self, client: QLocalSocket, key: int) -> None:
        try:
            data = bytes(client.readAll())
        except RuntimeError:
            return
        if not data:
            return
        buf = self._buffers.setdefault(key, bytearray())
        buf.extend(data)
        self._process_buffer(key)

    def _on_disconnected(self, client: QLocalSocket, key: int) -> None:
        try:
            if client.bytesAvailable() > 0:
                buf = self._buffers.setdefault(key, bytearray())
                buf.extend(bytes(client.readAll()))
        except RuntimeError:
            pass
        self._process_buffer(key, flush_remainder=True)
        self._buffers.pop(key, None)
        try:
            client.deleteLater()
        except RuntimeError:
            pass

    def _process_buffer(self, key: int, flush_remainder: bool = False) -> None:
        buf = self._buffers.get(key)
        if not buf:
            return
        while b"\n" in buf:
            idx = buf.index(b"\n")
            raw = bytes(buf[:idx]).strip()
            del buf[: idx + 1]
            self._emit_payload(raw)
        if flush_remainder and buf:
            raw = bytes(buf).strip()
            buf.clear()
            if raw:
                self._emit_payload(raw)

    def _emit_payload(self, raw: bytes) -> None:
        if not raw:
            return
        try:
            obj = json.loads(raw.decode("utf-8"))
            if isinstance(obj, dict):
                self.arguments_received.emit(obj)
        except Exception as exc:
            logger.warning("Malformed IPC payload: %s", exc)

    def close(self) -> None:
        if self._server is not None:
            self._server.close()
            QLocalServer.removeServer(self.server_name)
            self._server = None
