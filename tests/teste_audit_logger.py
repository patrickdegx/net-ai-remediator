
import json
import pytest

from src.security.audit_logger import AuditLogger


def test_registra_evento_de_auditoria(tmp_path):
    arquivo = tmp_path / "audit.jsonl"
    audit = AuditLogger(str(arquivo))

    registro = audit.registrar_evento(
        evento="APPROVAL_REQUESTED",
        equipamento="router-borda-sp01",
        incidente_id="INC-001",
        acao_id="clear_counters",
    )

    assert arquivo.exists()
    assert registro["evento"] == "APPROVAL_REQUESTED"
    assert registro["equipamento"] == "router-borda-sp01"

    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    assert dados["incidente_id"] == "INC-001"


def test_lista_eventos_registrados(tmp_path):
    audit = AuditLogger(str(tmp_path / "audit.jsonl"))

    audit.registrar_evento(
        evento="APPROVAL_GRANTED",
        responsavel="administrador",
    )

    eventos = audit.listar_eventos()

    assert len(eventos) == 1
    assert eventos[0]["evento"] == "APPROVAL_GRANTED"


def test_rejeita_evento_desconhecido(tmp_path):
    audit = AuditLogger(str(tmp_path / "audit.jsonl"))

    with pytest.raises(ValueError):
        audit.registrar_evento(
            evento="EVENTO_INEXISTENTE"
        )


def test_arquivo_inexistente_retorna_lista_vazia(tmp_path):
    audit = AuditLogger(str(tmp_path / "audit.jsonl"))

    assert audit.listar_eventos() == []


def test_registra_multiplos_eventos(tmp_path):
    audit = AuditLogger(str(tmp_path / "audit.jsonl"))

    audit.registrar_evento("APPROVAL_REQUESTED")
    audit.registrar_evento("APPROVAL_GRANTED")
    audit.registrar_evento("EXECUTION_SUCCEEDED")

    eventos = audit.listar_eventos()

    assert len(eventos) == 3
