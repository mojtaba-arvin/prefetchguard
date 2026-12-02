"""TCP fault proxy that drops PostgreSQL's post-commit ReadyForQuery acknowledgement."""

from __future__ import annotations

import contextlib
import socket
import struct
import threading


class DropCommitAckProxy:
    """Forward one PostgreSQL connection and drop its first committed INSERT response.

    The proxy observes PostgreSQL's frontend protocol. It marks an INSERT when
    its Execute message is sent, then drops the backend ReadyForQuery message
    whose transaction status is idle (I). For an explicit transaction, that
    idle response follows COMMIT; for autocommit, it follows the statement's
    implicit commit. The server has committed, but the client never receives
    the acknowledgement that ends the transaction.
    """

    def __init__(self, upstream_host: str, upstream_port: int) -> None:
        self._upstream_host = upstream_host
        self._upstream_port = upstream_port
        self._listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._listener.bind(("127.0.0.1", 0))
        self._listener.listen(1)
        self._listener.settimeout(0.25)
        self.port = self._listener.getsockname()[1]
        self._stop = threading.Event()
        self._dropped = threading.Event()
        self._threads: list[threading.Thread] = []
        self._sockets: set[socket.socket] = set()
        self._lock = threading.Lock()
        self._started = False

    @property
    def dropped_commit_ack(self) -> bool:
        return self._dropped.is_set()

    def start(self) -> None:
        if self._started:
            raise RuntimeError("proxy already started")
        self._started = True
        thread = threading.Thread(target=self._serve, daemon=True)
        self._threads.append(thread)
        thread.start()

    def wait_for_drop(self, timeout: float = 10.0) -> bool:
        return self._dropped.wait(timeout)

    def close(self) -> None:
        self._stop.set()
        with contextlib.suppress(OSError):
            self._listener.close()
        with self._lock:
            sockets = list(self._sockets)
        for connection in sockets:
            self._close_socket(connection)
        for thread in self._threads:
            thread.join(timeout=2)

    def _track_socket(self, connection: socket.socket) -> None:
        with self._lock:
            self._sockets.add(connection)

    def _close_socket(self, connection: socket.socket) -> None:
        with contextlib.suppress(OSError):
            connection.shutdown(socket.SHUT_RDWR)
        with contextlib.suppress(OSError):
            connection.close()
        with self._lock:
            self._sockets.discard(connection)

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                client, _ = self._listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            handler = threading.Thread(
                target=self._handle, args=(client,), daemon=True
            )
            self._threads.append(handler)
            handler.start()

    def _handle(self, client: socket.socket) -> None:
        try:
            upstream = socket.create_connection(
                (self._upstream_host, self._upstream_port), timeout=5
            )
        except OSError:
            self._close_socket(client)
            return
        self._track_socket(client)
        self._track_socket(upstream)
        closed = threading.Event()
        insert_parsed = threading.Event()
        insert_executed = threading.Event()

        def close_pair() -> None:
            if closed.is_set():
                return
            closed.set()
            self._close_socket(client)
            self._close_socket(upstream)

        def client_to_server() -> None:
            buffer = bytearray()
            startup_pending = True
            try:
                while not closed.is_set():
                    data = client.recv(65536)
                    if not data:
                        break
                    buffer.extend(data)
                    if startup_pending:
                        if len(buffer) < 4:
                            upstream.sendall(data)
                            continue
                        startup_length = struct.unpack("!I", buffer[:4])[0]
                        if len(buffer) < startup_length:
                            upstream.sendall(data)
                            continue
                        del buffer[:startup_length]
                        startup_pending = False
                    while len(buffer) >= 5:
                        message_length = struct.unpack("!I", buffer[1:5])[0]
                        total_length = 1 + message_length
                        if message_length < 4:
                            raise RuntimeError("invalid PostgreSQL frontend frame")
                        if len(buffer) < total_length:
                            break
                        frame = bytes(buffer[:total_length])
                        del buffer[:total_length]
                        message_type = frame[:1]
                        lowered = frame.lower()
                        if message_type == b"P" and b"insert" in lowered:
                            insert_parsed.set()
                        elif message_type == b"E" and insert_parsed.is_set():
                            insert_executed.set()
                        elif message_type == b"Q" and b"insert" in lowered:
                            insert_executed.set()
                    upstream.sendall(data)
            except (OSError, RuntimeError):
                pass
            finally:
                close_pair()

        def server_to_client() -> None:
            buffer = bytearray()
            try:
                while not closed.is_set():
                    data = upstream.recv(65536)
                    if not data:
                        break
                    buffer.extend(data)
                    outgoing = bytearray()
                    while len(buffer) >= 5:
                        message_length = struct.unpack("!I", buffer[1:5])[0]
                        total_length = 1 + message_length
                        if message_length < 4:
                            raise RuntimeError("invalid PostgreSQL backend frame")
                        if len(buffer) < total_length:
                            break
                        frame = bytes(buffer[:total_length])
                        del buffer[:total_length]
                        if (
                            frame[:1] == b"Z"
                            and frame[5:6] == b"I"
                            and insert_executed.is_set()
                        ):
                            if outgoing:
                                client.sendall(outgoing)
                            self._dropped.set()
                            close_pair()
                            return
                        outgoing.extend(frame)
                    if outgoing:
                        client.sendall(outgoing)
            except (OSError, RuntimeError):
                pass
            finally:
                close_pair()

        client_thread = threading.Thread(target=client_to_server, daemon=True)
        server_thread = threading.Thread(target=server_to_client, daemon=True)
        self._threads.extend((client_thread, server_thread))
        client_thread.start()
        server_thread.start()
        client_thread.join()
        server_thread.join()
        close_pair()
