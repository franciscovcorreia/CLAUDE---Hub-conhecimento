import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledge_hub.config import Config  # noqa: E402
from knowledge_hub.core.taxonomy import Taxonomy  # noqa: E402
from knowledge_hub.demo.generate import generate  # noqa: E402
from knowledge_hub.indexing.library import Library  # noqa: E402
from knowledge_hub.indexing.service import IndexService  # noqa: E402
from knowledge_hub.search.engine import SearchEngine  # noqa: E402
from knowledge_hub.storage import db  # noqa: E402


@pytest.fixture(scope="session")
def demo_root(tmp_path_factory) -> Path:
    return generate(tmp_path_factory.mktemp("demo"))


@pytest.fixture()
def config(tmp_path) -> Config:
    c = Config(tmp_path / "home")
    c.settings.workers = 1
    c.settings.backup_before_indexing = False
    return c


@pytest.fixture()
def conn(config):
    c = db.connect(config.db_path)
    yield c
    c.close()


@pytest.fixture(scope="session")
def indexed(tmp_path_factory, demo_root):
    """Biblioteca de demonstração indexada uma vez para os testes de pesquisa."""
    home = tmp_path_factory.mktemp("home_indexed")
    cfg = Config(home)
    cfg.settings.workers = 2
    cfg.settings.backup_before_indexing = False
    conn = db.connect(cfg.db_path)
    lib = Library(conn)
    a, _ = lib.add_folder(str(demo_root / "Pasta_A_Inovacao"))
    lib.add_folder(str(demo_root / "Pasta_A_Inovacao" / "5G"))  # sobreposta
    lib.add_folder(str(demo_root / "Pasta_B_Contributos"))
    lib.add_folder(str(demo_root / "Pasta_C_Consultas_Publicas"))
    lib.add_exclusion(a, str(demo_root / "Pasta_A_Inovacao" / "Arquivo_Excluir"))
    report = IndexService(cfg).run()
    engine = SearchEngine(conn, Taxonomy(cfg.load_taxonomy()), {x["id"]: x for x in cfg.load_authors()})
    yield {"config": cfg, "conn": conn, "report": report, "engine": engine, "root": demo_root}
    conn.close()


def make_tree(base: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return base


@pytest.fixture()
def tree_factory():
    return make_tree


def has_soffice() -> bool:
    from knowledge_hub.extractors.legacy import find_soffice
    return find_soffice() is not None


IS_WINDOWS = os.name == "nt"
