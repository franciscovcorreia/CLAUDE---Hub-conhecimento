"""Garantias de funcionamento local: sem módulos de rede e com bloqueio de ligações."""
import ast
import socket
from pathlib import Path

import pytest

from knowledge_hub import security

SRC = Path(__file__).resolve().parents[1] / "src" / "knowledge_hub"
FORBIDDEN = {"requests", "urllib.request", "urllib3", "http.client", "httpx", "aiohttp", "ftplib", "smtplib",
             "socket", "websocket", "openai", "anthropic", "google.generativeai", "boto3", "azure"}
ALLOWED_FILES = {"security.py"}


def test_codigo_nao_importa_modulos_de_rede():
    offenders = []
    for py in SRC.rglob("*.py"):
        if py.name in ALLOWED_FILES:
            continue
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for n in names:
                if any(n == f or n.startswith(f + ".") for f in FORBIDDEN):
                    offenders.append(f"{py.name}: {n}")
    assert offenders == []


def test_bloqueio_de_rede_impede_ligacoes_externas():
    security.install_network_guard()
    try:
        with pytest.raises(security.NetworkBlocked):
            socket.create_connection(("192.0.2.1", 80), timeout=1)
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        with pytest.raises(security.NetworkBlocked):
            s.connect(("example.com", 443))
        s.close()
    finally:
        security.remove_network_guard()


def test_bloqueio_permite_ligacoes_locais():
    security.install_network_guard()
    try:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        c = socket.create_connection(srv.getsockname(), timeout=2)
        c.close()
        srv.close()
    finally:
        security.remove_network_guard()


def test_definicao_de_bloqueio_ativa_por_defeito_e_configuravel(tmp_path):
    from knowledge_hub.config import Config
    cfg = Config(tmp_path)
    assert cfg.settings.block_network is True
    cfg.settings.block_network = False
    cfg.save_settings()
    assert Config(tmp_path).settings.block_network is False


def test_libreoffice_executado_sem_acesso_a_rede(monkeypatch, tmp_path):
    from knowledge_hub.extractors import legacy
    seen = {}

    def fake_run(cmd, **kw):
        seen.update(kw.get("env") or {})
        class R:
            returncode = 0
        return R()

    monkeypatch.setattr(legacy.subprocess, "run", fake_run)
    legacy._convert_soffice("soffice", str(tmp_path / "a.doc"), "docx", str(tmp_path), block_network=True)
    assert seen.get("HTTPS_PROXY") == "http://127.0.0.1:9"
