"""Lote 2: contributos da equipa sem sigla GIN/DGII-GIN, sem novos falsos positivos (conjunto «sem_sigla»)."""
import sys
from pathlib import Path


def test_conjunto_sem_sigla(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import avaliar_pesquisa
    from knowledge_hub.demo.benchmark import generate
    generate(tmp_path / "s", "sem_sigla")
    r = avaliar_pesquisa.evaluate(tmp_path / "s")
    a = r["contributos_autonomos"]
    assert a["fp"] == 0 and a["fn"] == 0
    assert r["classificacao_institucional"]["fp"] == 0  # sem sigla nunca é contributo institucional GIN
    assert r["pesquisa"]["documentos_proibidos_mostrados"] == 0
    docs = r["classificacao_por_documento"]
    assert docs["L08"][0] is None  # carta de operador com estrutura de contributo: documento de terceiros
