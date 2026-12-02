"""Lote 2: pastas temporárias controladas pela aplicação."""
import os
import sys
import tempfile
import time

import pytest

from knowledge_hub import tempfiles
from knowledge_hub.extractors import ExtractContext
from knowledge_hub.extractors.legacy import converted, find_soffice


def test_prepara_pasta_privada_e_remove_restos(tmp_path):
    t = tmp_path / "tmp"
    t.mkdir()
    old = t / "kh_conv_antigo"
    old.mkdir()
    (old / "copia.docx").write_bytes(b"x")
    past = time.time() - 3600
    os.utime(old, (past, past))
    recent = t / "kh_anexos_em_uso"
    recent.mkdir()
    other = t / "ficheiro_do_utilizador.txt"
    other.write_text("não tocar")
    tempfiles.prepare(t)
    assert not old.exists() and recent.exists() and other.exists()
    if sys.platform != "win32":
        assert (t.stat().st_mode & 0o777) == 0o700
    d = tempfiles.make_dir("teste_", t)
    assert os.path.dirname(d) == str(t)
    if sys.platform != "win32":
        assert (os.stat(d).st_mode & 0o777) == 0o700


@pytest.mark.skipif(not find_soffice(), reason="LibreOffice não instalado")
def test_conversao_usa_e_limpa_a_pasta_da_aplicacao(tmp_path):
    from knowledge_hub.demo.ooxml_builders import build_docx
    src = tmp_path / "x.odt"
    docx = tmp_path / "x.docx"
    docx.write_bytes(build_docx(blocks=[("p", ["[EXEMPLO FICTÍCIO] texto"])]))
    import subprocess
    subprocess.run([find_soffice(), "--headless", f"-env:UserInstallation={(tmp_path / 'p').as_uri()}",
                    "--convert-to", "odt", "--outdir", str(tmp_path), str(docx)], capture_output=True, timeout=240)
    assert src.exists()
    app_tmp = tmp_path / "home_tmp"
    before = set(os.listdir(tempfile.gettempdir()))
    with converted(str(src), "docx", ExtractContext(tmp_dir=str(app_tmp))) as (out, how):
        assert out and os.path.dirname(os.path.dirname(out)) == str(app_tmp)
        assert tempfiles.leftovers(app_tmp)
    assert tempfiles.leftovers(app_tmp) == []
    novos = {n for n in set(os.listdir(tempfile.gettempdir())) - before if n.startswith("kh_")}
    assert not novos


def test_indexacao_de_anexos_nao_deixa_restos(indexed):
    cfg = indexed["config"]
    assert tempfiles.leftovers(cfg.tmp_dir) == []
