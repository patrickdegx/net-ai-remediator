
import pytest

from src.security.approval_manager import (
    ApprovalManager,
    ApprovalStatus,
)
from src.security.approved_executor import executar_acao_aprovada
from src.security.policy_engine import ACOES


EQUIPAMENTO = "router-borda-sp01"
ACAO = "clear_counters"


class DriverMonitorado:
    def __init__(self):
        self.comandos_executados = []

    def aplicar_remediacao(self, comando):
        self.comandos_executados.append(comando)
        return True


def criar_aprovacao(manager):
    solicitacao = manager.solicitar_aprovacao(
        equipamento=EQUIPAMENTO,
        acao_id=ACAO,
        solicitante="teste",
        incidente_id="INC-EXECUTOR-001",
    )

    manager.aprovar(
        request_id=solicitacao.request_id,
        responsavel="administrador",
        justificativa="Teste de proteção do executor.",
    )

    return solicitacao


def test_bloqueia_comando_quando_catalogo_e_alterado(monkeypatch):
    manager = ApprovalManager()
    solicitacao = criar_aprovacao(manager)
    driver = DriverMonitorado()

    comando_original = ACOES[ACAO]

    # Simula alteração do comando autorizado após a aprovação.
    monkeypatch.setitem(
        ACOES,
        ACAO,
        "comando_adulterado",
    )

    with pytest.raises(PermissionError):
        executar_acao_aprovada(
            approval_manager=manager,
            driver=driver,
            request_id=solicitacao.request_id,
            equipamento=EQUIPAMENTO,
            acao_id=ACAO,
        )

    assert driver.comandos_executados == []

    resultado = manager.obter_solicitacao(
        solicitacao.request_id
    )
    assert resultado.status == ApprovalStatus.APPROVED

    # Confirma que o teste realmente alterou o catálogo.
    assert ACOES[ACAO] != comando_original


def test_bloqueia_acao_diferente_da_aprovada():
    manager = ApprovalManager()
    solicitacao = criar_aprovacao(manager)
    driver = DriverMonitorado()

    with pytest.raises(PermissionError):
        executar_acao_aprovada(
            approval_manager=manager,
            driver=driver,
            request_id=solicitacao.request_id,
            equipamento=EQUIPAMENTO,
            acao_id="show_logging",
        )

    assert driver.comandos_executados == []

    resultado = manager.obter_solicitacao(
        solicitacao.request_id
    )
    assert resultado.status == ApprovalStatus.APPROVED


def test_bloqueia_equipamento_diferente_da_aprovacao():
    manager = ApprovalManager()
    solicitacao = criar_aprovacao(manager)
    driver = DriverMonitorado()

    with pytest.raises(PermissionError):
        executar_acao_aprovada(
            approval_manager=manager,
            driver=driver,
            request_id=solicitacao.request_id,
            equipamento="router-desconhecido",
            acao_id=ACAO,
        )

    assert driver.comandos_executados == []

    resultado = manager.obter_solicitacao(
        solicitacao.request_id
    )
    assert resultado.status == ApprovalStatus.APPROVED


def test_bloqueia_acao_desconhecida():
    manager = ApprovalManager()
    solicitacao = criar_aprovacao(manager)
    driver = DriverMonitorado()

    with pytest.raises(PermissionError):
        executar_acao_aprovada(
            approval_manager=manager,
            driver=driver,
            request_id=solicitacao.request_id,
            equipamento=EQUIPAMENTO,
            acao_id="executar_comando_desconhecido",
        )

    assert driver.comandos_executados == []

    resultado = manager.obter_solicitacao(
        solicitacao.request_id
    )
    assert resultado.status == ApprovalStatus.APPROVED
