
import pytest

from src.security.approval_manager import (
    ApprovalManager,
    ApprovalStatus,
)
from src.security.policy_engine import Decision


@pytest.fixture
def manager():
    return ApprovalManager()


def criar_solicitacao(manager):
    return manager.solicitar_aprovacao(
        equipamento="router-borda-sp01",
        acao_id="clear_counters",
        solicitante="operador",
        incidente_id="INC-TESTE-001",
    )


def test_cria_solicitacao_pendente(manager):
    solicitacao = criar_solicitacao(manager)

    assert solicitacao.status == ApprovalStatus.PENDING
    assert solicitacao.equipamento == "router-borda-sp01"
    assert solicitacao.acao_id == "clear_counters"
    assert solicitacao.comando == "clear counters"


def test_aprova_solicitacao_pendente(manager):
    solicitacao = criar_solicitacao(manager)

    resultado = manager.aprovar(
        request_id=solicitacao.request_id,
        responsavel="administrador",
        justificativa="Ação autorizada.",
    )

    assert resultado.status == ApprovalStatus.APPROVED
    assert resultado.responsavel == "administrador"


def test_rejeita_solicitacao_pendente(manager):
    solicitacao = criar_solicitacao(manager)

    resultado = manager.rejeitar(
        request_id=solicitacao.request_id,
        responsavel="administrador",
        justificativa="Ação não autorizada.",
    )

    assert resultado.status == ApprovalStatus.REJECTED


def test_nao_aprova_solicitacao_ja_aprovada(manager):
    solicitacao = criar_solicitacao(manager)

    manager.aprovar(
        request_id=solicitacao.request_id,
        responsavel="administrador",
    )

    with pytest.raises(ValueError):
        manager.aprovar(
            request_id=solicitacao.request_id,
            responsavel="administrador",
        )


def test_nao_rejeita_solicitacao_ja_aprovada(manager):
    solicitacao = criar_solicitacao(manager)

    manager.aprovar(
        request_id=solicitacao.request_id,
        responsavel="administrador",
    )

    with pytest.raises(ValueError):
        manager.rejeitar(
            request_id=solicitacao.request_id,
            responsavel="administrador",
        )


def test_nao_cria_solicitacao_para_acao_automatica(manager):
    with pytest.raises(ValueError):
        manager.solicitar_aprovacao(
            equipamento="router-borda-sp01",
            acao_id="show_logging",
            solicitante="operador",
        )


def test_nao_cria_solicitacao_para_acao_bloqueada(manager):
    with pytest.raises(PermissionError):
        manager.solicitar_aprovacao(
            equipamento="equipamento-desconhecido",
            acao_id="clear_counters",
            solicitante="operador",
        )


def test_verifica_aprovacao_corretamente(manager):
    solicitacao = criar_solicitacao(manager)

    manager.aprovar(
        request_id=solicitacao.request_id,
        responsavel="administrador",
    )

    assert manager.verificar_aprovacao(
        request_id=solicitacao.request_id,
        equipamento="router-borda-sp01",
        acao_id="clear_counters",
    )

    assert not manager.verificar_aprovacao(
        request_id=solicitacao.request_id,
        equipamento="outro-router",
        acao_id="clear_counters",
    )


def test_lista_solicitacoes_pendentes(manager):
    solicitacao = criar_solicitacao(manager)

    assert len(manager.listar_pendentes()) == 1

    manager.aprovar(
        request_id=solicitacao.request_id,
        responsavel="administrador",
    )

    assert len(manager.listar_pendentes()) == 0
