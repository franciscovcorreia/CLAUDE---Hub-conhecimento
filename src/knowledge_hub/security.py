"""Bloqueio de ligações de rede a partir do processo da aplicação.

A aplicação não precisa de rede. Como defesa adicional, ao arrancar, qualquer
tentativa de ligação a um endereço que não seja local (127.0.0.0/8, ::1) feita
através do módulo socket do Python é recusada. Isto protege contra
dependências que tentem comunicar com o exterior (por exemplo, telemetria).
A abertura de ficheiros no programa associado (Word, Excel, ...) é feita pelo
sistema operativo e não é afetada.
"""
from __future__ import annotations

import ipaddress
import socket

_original_connect = socket.socket.connect
_original_connect_ex = socket.socket.connect_ex
_original_create_connection = socket.create_connection
_original_getaddrinfo = socket.getaddrinfo
_installed = False
BLOCKED: list[str] = []  # tentativas bloqueadas neste processo (apenas o destino; usado pelo autoteste)


class NetworkBlocked(OSError):
    def __init__(self, msg: str):
        BLOCKED.append(msg)
        super().__init__(msg)


def _is_local(host) -> bool:
    if host in ("localhost", "", None):
        return True
    try:
        return ipaddress.ip_address(str(host).split("%")[0]).is_loopback
    except ValueError:
        return False


def _check(address):
    if isinstance(address, tuple) and address:
        if not _is_local(address[0]):
            raise NetworkBlocked(f"Ligação de rede bloqueada pelo Knowledge Hub: {address[0]}")
    # AF_UNIX (caminhos) é local


def _connect(self, address):
    if self.family in (socket.AF_INET, socket.AF_INET6):
        _check(address)
    return _original_connect(self, address)


def _connect_ex(self, address):
    if self.family in (socket.AF_INET, socket.AF_INET6):
        _check(address)
    return _original_connect_ex(self, address)


def _create_connection(address, *args, **kwargs):
    _check(address)
    return _original_create_connection(address, *args, **kwargs)


def _getaddrinfo(host, *args, **kwargs):
    if not _is_local(host if not isinstance(host, bytes) else host.decode()):
        raise NetworkBlocked(f"Resolução de nomes bloqueada pelo Knowledge Hub: {host}")
    return _original_getaddrinfo(host, *args, **kwargs)


def install_network_guard() -> None:
    global _installed
    socket.socket.connect = _connect
    socket.socket.connect_ex = _connect_ex
    socket.create_connection = _create_connection
    socket.getaddrinfo = _getaddrinfo
    _installed = True


def remove_network_guard() -> None:
    global _installed
    socket.socket.connect = _original_connect
    socket.socket.connect_ex = _original_connect_ex
    socket.create_connection = _original_create_connection
    socket.getaddrinfo = _original_getaddrinfo
    _installed = False


def is_installed() -> bool:
    return _installed
