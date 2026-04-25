from __future__ import annotations

import socket
from contextlib import closing


class NoAvailablePortError(RuntimeError):
    pass


def is_port_available(port: int, host: str = "127.0.0.1") -> bool:
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError:
            return False
        return True


def find_available_port(preferred: int = 11434, host: str = "127.0.0.1", attempts: int = 100) -> int:
    if attempts <= 0:
        raise ValueError("attempts must be positive")

    for port in range(preferred, preferred + attempts):
        if is_port_available(port, host):
            return port

    raise NoAvailablePortError(
        f"No available port found on {host} in range {preferred}-{preferred + attempts - 1}"
    )
