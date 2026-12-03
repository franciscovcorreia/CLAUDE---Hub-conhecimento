"""Modo --autoteste (sem interface, dados fictícios, relatório JSON)."""
import json
import socket

from knowledge_hub import security, selftest


def test_autoteste_aprovado_sem_rede(tmp_path):
    rel = tmp_path / "autoteste.json"
    code = selftest.main(["--autoteste", "--relatorio", str(rel)])
    data = json.loads(rel.read_text("utf-8"))
    assert code == 0 and data["aprovado"], [c for c in data["verificacoes"] if c["resultado"] != "aprovado"]
    nomes = {c["verificacao"] for c in data["verificacoes"]}
    assert {"Pesquisa", "Filtro de autoria", "Sem comunicações de rede",
            "Cópia de segurança, verificação e reposição"} <= nomes
    assert "pasta_de_dados_do_utilizador" in data and data["versao"]
    texto = rel.read_text("utf-8")
    assert "cabos submarinos são" not in texto  # o relatório não contém texto dos documentos


def test_tentativa_de_rede_e_registada():
    was = security.is_installed()
    security.install_network_guard()
    try:
        socket.create_connection(("192.0.2.10", 80), timeout=1)
    except OSError:
        pass
    finally:
        if not was:
            security.remove_network_guard()
    assert any("192.0.2.10" in b for b in security.BLOCKED)
