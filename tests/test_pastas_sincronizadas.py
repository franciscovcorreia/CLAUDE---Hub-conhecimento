"""Deteção de pastas sincronizadas (aviso de risco; secção 12.2)."""
from knowledge_hub.services import sync_folders as sf


def test_nomes_habituais(tmp_path):
    assert sf.detect(tmp_path / "OneDrive - ANACOM" / "Inovacao") == "OneDrive"
    assert sf.detect(tmp_path / "Dropbox" / "x") == "Dropbox"
    assert sf.detect(tmp_path / "Google Drive" / "My Drive") == "Google Drive"
    assert sf.detect(tmp_path / "SharePoint" / "Equipa") == "SharePoint"
    assert sf.detect(tmp_path / "Documentos" / "Inovacao") is None
    assert sf.detect(tmp_path / "OneDriveTools") is None  # só nomes completos


def test_variaveis_onedrive(tmp_path, monkeypatch):
    root = tmp_path / "Empresa"
    root.mkdir()
    monkeypatch.setenv("OneDriveCommercial", str(root))
    assert sf.detect(root / "pasta") == "SharePoint"
    assert sf.detect(tmp_path / "outra") is None


def test_avisos(tmp_path):
    assert sf.warning_for_data(tmp_path / "dados") == ""
    assert "cloud" in sf.warning_for_data(tmp_path / "OneDrive" / "KnowledgeHub")
    assert "sincronizada" in sf.warning_for_library(tmp_path / "Dropbox")
    assert "excertos" in sf.warning_for_export(tmp_path / "Google Drive" / "r.csv")
