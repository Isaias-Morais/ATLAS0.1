
import os
import time

import pytest

import backend.app.ai.prompt_builder as prompt_builder_module
from backend.app.ai.prompt_builder import PromptBuilder, AgenteSnapshot


@pytest.fixture
def documentos_teste(tmp_path, monkeypatch):
    monkeypatch.setattr(
        prompt_builder_module,
        "BASE_DIR",
        str(tmp_path)
    )

    (tmp_path / "AGENT.md").write_text(
        "Identidade do Atlas",
        encoding="utf-8"
    )

    (tmp_path / "CONTRATO_IA.md").write_text(
        "Contrato de interpretação",
        encoding="utf-8"
    )

    return tmp_path


def test_criar_snapshot(documentos_teste):
    builder = PromptBuilder("AGENT.md", "CONTRATO_IA.md")

    snapshot = builder.create_snapshot()

    assert isinstance(snapshot, AgenteSnapshot)
    assert isinstance(snapshot.instructions, str)
    assert isinstance(snapshot.version, str)
    assert len(snapshot.version) == 64


def test_snapshot_contem_os_dois_documentos(documentos_teste):
    builder = PromptBuilder("AGENT.md", "CONTRATO_IA.md")

    snapshot = builder.create_snapshot()

    assert "Identidade do Atlas" in snapshot.instructions
    assert "Contrato de interpretação" in snapshot.instructions


def test_snapshot_mantem_mesmo_hash(documentos_teste):
    builder = PromptBuilder("AGENT.md", "CONTRATO_IA.md")

    snapshot1 = builder.create_snapshot()
    snapshot2 = builder.create_snapshot()

    assert snapshot1.version == snapshot2.version
    assert snapshot1.instructions == snapshot2.instructions


def test_snapshot_e_imutavel(documentos_teste):
    builder = PromptBuilder("AGENT.md", "CONTRATO_IA.md")

    snapshot = builder.create_snapshot()

    with pytest.raises(AttributeError):
        snapshot.instructions = "Novas instruções"


@pytest.mark.parametrize(
    "nome_arquivo",
    ["AGENT.md", "CONTRATO_IA.md"]
)
def test_hash_muda_quando_documento_e_alterado(
    documentos_teste,
    nome_arquivo
):
    builder = PromptBuilder("AGENT.md", "CONTRATO_IA.md")

    snapshot1 = builder.create_snapshot()

    caminho = documentos_teste / nome_arquivo

    caminho.write_text(
        "Conteúdo atualizado",
        encoding="utf-8"
    )

    # Garante que a data de modificação seja diferente.
    novo_mtime = time.time() + 5
    os.utime(caminho, (novo_mtime, novo_mtime))

    # Força a atualização do cache desse documento.
    builder.carregar_md(nome_arquivo, ttl_segundos=0)

    snapshot2 = builder.create_snapshot()

    assert snapshot1.version != snapshot2.version
