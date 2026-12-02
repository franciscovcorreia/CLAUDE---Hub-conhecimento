"""Seleção de várias pastas, leitura recursiva, sobreposição, exclusões, ligações e erros."""
import os
import subprocess

import pytest

from knowledge_hub.extractors import SUPPORTED_EXTENSIONS
from knowledge_hub.indexing.library import Library
from knowledge_hub.indexing.scanner import ScanStats, scan_folders, walk_files
from knowledge_hub.indexing.service import IndexService
from knowledge_hub.storage.db import path_key

from .conftest import IS_WINDOWS


def scan(conn, **kw):
    return scan_folders(conn, None, extensions=SUPPORTED_EXTENSIONS, **kw)


def test_adicionar_varias_pastas_e_remover(conn, tmp_path, tree_factory):
    a = tree_factory(tmp_path / "A", {"x.txt": "a"})
    b = tree_factory(tmp_path / "B", {"y.txt": "b"})
    c = tree_factory(tmp_path / "C", {"z.txt": "c"})
    lib = Library(conn)
    ids = [lib.add_folder(str(p))[0] for p in (a, b, c)]
    assert [f.path for f in lib.folders()] == [str(a), str(b), str(c)]
    scan(conn)
    assert conn.execute("SELECT COUNT(*) FROM files").fetchone()[0] == 3
    lib.remove_folder(ids[1])
    assert [f.path for f in lib.folders()] == [str(a), str(c)]
    names = {r[0] for r in conn.execute("SELECT name FROM files")}
    assert names == {"x.txt", "z.txt"}


def test_pasta_duplicada_ou_inexistente(conn, tmp_path):
    lib = Library(conn)
    lib.add_folder(str(tmp_path))
    with pytest.raises(ValueError):
        lib.add_folder(str(tmp_path))
    with pytest.raises(ValueError):
        lib.add_folder(str(tmp_path / "nao_existe"))


def test_leitura_recursiva_sem_limite_de_profundidade(conn, tmp_path, tree_factory):
    deep = "/".join(f"n{i}" for i in range(40))
    tree_factory(tmp_path / "R", {f"{deep}/fundo.txt": "texto", "topo.txt": "t", "ignorado.xyz": "x",
                                  "~$bloqueio.docx": "x", "sub/Thumbs.db": "x"})
    Library(conn).add_folder(str(tmp_path / "R"))
    s = scan(conn)
    names = {r[0] for r in conn.execute("SELECT name FROM files")}
    assert names == {"fundo.txt", "topo.txt"}
    assert s.new == 2


def test_pastas_sobrepostas_nao_duplicam(conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "R", {"a/b/c.txt": "1", "a/d.txt": "2"})
    lib = Library(conn)
    lib.add_folder(str(tmp_path / "R"))
    _, warnings = lib.add_folder(str(tmp_path / "R" / "a"))
    assert warnings and "contida" in warnings[0]
    s = scan(conn)
    assert s.seen == 2
    assert conn.execute("SELECT COUNT(*) FROM files").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM file_folders").fetchone()[0] == 4  # cada ficheiro ligado às 2 pastas


def test_remover_pasta_sobreposta_mantem_ficheiros_da_outra(conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "R", {"a/c.txt": "1", "x.txt": "2"})
    lib = Library(conn)
    r, _ = lib.add_folder(str(tmp_path / "R"))
    a, _ = lib.add_folder(str(tmp_path / "R" / "a"))
    scan(conn)
    lib.remove_folder(r)
    assert {x[0] for x in conn.execute("SELECT name FROM files")} == {"c.txt"}


def test_excluir_subpasta(conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "R", {"manter/a.txt": "1", "excluir/b.txt": "2", "excluir/sub/c.txt": "3"})
    lib = Library(conn)
    fid, _ = lib.add_folder(str(tmp_path / "R"))
    scan(conn)
    assert conn.execute("SELECT COUNT(*) FROM files").fetchone()[0] == 3
    lib.add_exclusion(fid, str(tmp_path / "R" / "excluir"))
    assert {x[0] for x in conn.execute("SELECT name FROM files")} == {"a.txt"}
    scan(conn)
    assert {x[0] for x in conn.execute("SELECT name FROM files")} == {"a.txt"}
    with pytest.raises(ValueError):
        lib.add_exclusion(fid, str(tmp_path))  # fora da pasta


def test_caminhos_originais_preservados(conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "Pasta Com Espaços e Acentuação", {"Sub Pasta/Relatório final (v2).txt": "x"})
    Library(conn).add_folder(str(tmp_path / "Pasta Com Espaços e Acentuação"))
    scan(conn)
    path = conn.execute("SELECT path FROM files").fetchone()[0]
    assert path == str(tmp_path / "Pasta Com Espaços e Acentuação" / "Sub Pasta" / "Relatório final (v2).txt")
    assert os.path.exists(path)


@pytest.mark.skipif(IS_WINDOWS, reason="ligações simbólicas no Windows exigem privilégios; junções testadas abaixo")
def test_ligacoes_simbolicas_nao_sao_seguidas_por_defeito(conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "R", {"a/x.txt": "1"})
    tree_factory(tmp_path / "Fora", {"y.txt": "2"})
    os.symlink(tmp_path / "R", tmp_path / "R" / "a" / "ciclo")
    os.symlink(tmp_path / "Fora", tmp_path / "R" / "ligacao_fora")
    Library(conn).add_folder(str(tmp_path / "R"))
    s = scan(conn)
    assert {x[0] for x in conn.execute("SELECT name FROM files")} == {"x.txt"}
    assert s.links_skipped == 2
    # com seguimento ativado: entra na ligação externa e evita o ciclo
    s2 = scan(conn, follow_links=True)
    assert {x[0] for x in conn.execute("SELECT name FROM files")} == {"x.txt", "y.txt"}
    assert s2.seen == 2


@pytest.mark.skipif(not IS_WINDOWS, reason="junções (junctions) só existem no Windows")
def test_juncoes_windows_nao_sao_seguidas(conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "R", {"a/x.txt": "1"})
    tree_factory(tmp_path / "Fora", {"y.txt": "2"})
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tmp_path / "R" / "juncao"), str(tmp_path / "Fora")], check=True,
                   capture_output=True)
    Library(conn).add_folder(str(tmp_path / "R"))
    s = scan(conn)
    assert {x[0] for x in conn.execute("SELECT name FROM files")} == {"x.txt"}
    assert s.links_skipped == 1


def test_erros_de_permissao_registados_e_leitura_continua(conn, tmp_path, tree_factory, monkeypatch):
    tree_factory(tmp_path / "R", {"ok/a.txt": "1", "bloqueada/b.txt": "2", "c.txt": "3"})
    real = os.scandir
    blocked = path_key(str(tmp_path / "R" / "bloqueada"))

    def fake(p):
        if path_key(str(p)) == blocked:
            raise PermissionError(13, "Permission denied", str(p))
        return real(p)

    monkeypatch.setattr(os, "scandir", fake)
    Library(conn).add_folder(str(tmp_path / "R"))
    s = scan(conn)
    assert {x[0] for x in conn.execute("SELECT name FROM files")} == {"a.txt", "c.txt"}
    assert any("permissão" in m for _, m in s.errors)
    assert conn.execute("SELECT COUNT(*) FROM errors WHERE stage='leitura de pastas'").fetchone()[0] == 1


def test_ficheiros_mantidos_quando_subpasta_fica_inacessivel(conn, tmp_path, tree_factory, monkeypatch):
    tree_factory(tmp_path / "R", {"sub/a.txt": "1", "b.txt": "2"})
    Library(conn).add_folder(str(tmp_path / "R"))
    scan(conn)
    real = os.scandir
    blocked = path_key(str(tmp_path / "R" / "sub"))
    monkeypatch.setattr(os, "scandir", lambda p: (_ for _ in ()).throw(PermissionError(13, "x", str(p)))
                        if path_key(str(p)) == blocked else real(p))
    scan(conn)
    assert {x[0] for x in conn.execute("SELECT name FROM files")} == {"a.txt", "b.txt"}


def test_pasta_indisponivel_mantem_indice(config, conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "R", {"a.txt": "Texto sobre 5G"})
    Library(conn).add_folder(str(tmp_path / "R"))
    IndexService(config).run()
    os.rename(tmp_path / "R", tmp_path / "R_desligada")
    s = scan(conn)
    assert s.unavailable == [str(tmp_path / "R")]
    assert conn.execute("SELECT COUNT(*) FROM files").fetchone()[0] == 1
    assert Library(conn).folders()[0].last_status == "indisponível"


def test_walk_files_cancelamento(tmp_path, tree_factory):
    import threading
    tree_factory(tmp_path, {f"d{i}/f{i}.txt": "x" for i in range(30)})
    ev = threading.Event()
    out = []
    for p, _ in walk_files(str(tmp_path), exclusions=set(), extensions=frozenset({".txt"}), cancel=ev):
        out.append(p)
        if len(out) == 5:
            ev.set()
    assert len(out) < 30


def test_atualizar_pasta_individual(config, conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "A", {"a.txt": "um"})
    tree_factory(tmp_path / "B", {"b.txt": "dois"})
    lib = Library(conn)
    a, _ = lib.add_folder(str(tmp_path / "A"))
    b, _ = lib.add_folder(str(tmp_path / "B"))
    IndexService(config).run(folder_ids=[a])
    st = dict(conn.execute("SELECT name, status FROM files").fetchall())
    assert st == {"a.txt": "indexado"}
    IndexService(config).run(folder_ids=[b])
    st = dict(conn.execute("SELECT name, status FROM files").fetchall())
    assert st == {"a.txt": "indexado", "b.txt": "indexado"}


def test_scan_stats_dataclass():
    assert ScanStats().seen == 0


def test_resumo_da_pasta_formatos_subpastas_prioritarios(indexed):
    from knowledge_hub.indexing.library import Library
    info = {f.path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]: f for f in Library(indexed["conn"]).folders()}
    a = info["Pasta_A_Inovacao"]
    assert a.formats.get(".docx") == 2 and a.formats.get(".pdf") == 1
    assert a.subfolders >= 8  # 5G, 2026, Consultas, Espectro, Nivel_5, Nivel_6, Copia, IA, Sandboxes
    assert a.priority_count >= 3 and "DOCX 2" in a.formats_text
