"""O repositório só pode conter código, configuração por defeito e documentação (CLAUDE.md, regras 3 e 4)."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_EXT = {".doc", ".docx", ".docm", ".pdf", ".xls", ".xlsx", ".xlsm", ".ppt", ".pptx", ".pptm", ".odt",
                 ".ods", ".odp", ".rtf", ".eml", ".msg", ".pst", ".ost", ".mbox", ".sqlite", ".sqlite3", ".db",
                 ".log", ".bak", ".zip", ".7z", ".rar", ".csv", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}
ALLOWED_DATA_DIRS = ("src/knowledge_hub/resources/", "docs/", ".github/")

pytestmark = pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(),
                                reason="repositório git indisponível")


def tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [l for l in out.splitlines() if l]


def test_sem_documentos_nem_bases_de_dados_no_repositorio():
    bad = [f for f in tracked_files() if Path(f).suffix.lower() in FORBIDDEN_EXT]
    assert bad == [], f"Ficheiros proibidos no repositório: {bad}"


def test_dados_estruturados_apenas_em_pastas_autorizadas():
    bad = [f for f in tracked_files() if Path(f).suffix.lower() in {".json", ".yaml", ".yml", ".txt", ".html", ".xml"}
           and not f.startswith(ALLOWED_DATA_DIRS) and f != "requirements.txt"]
    assert bad == [], f"Ficheiros de dados fora das pastas autorizadas: {bad}"


def test_nenhum_ficheiro_e_base_de_dados_sqlite():
    for f in tracked_files():
        p = ROOT / f
        if p.is_file():
            with open(p, "rb") as fh:
                assert fh.read(16) != b"SQLite format 3\x00", f


@pytest.mark.parametrize("path", ["Relatorio.docx", "x/y/contributo.pdf", "knowledge_hub.sqlite3", "backups/kh.sqlite3",
                                  "logs/knowledge_hub.log", "correio.msg", "arquivo.pst", "notas.txt",
                                  "config/author_allowlist.yaml", "definicoes.json", "tmp/x", "~$aberto.docx"])
def test_gitignore_exclui_dados_sensiveis(path):
    r = subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=ROOT)
    assert r.returncode == 0, f"{path} não está excluído pelo .gitignore"
