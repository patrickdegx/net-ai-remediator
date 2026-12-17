
import pytest

from src.security.approval_manager import (
    ApprovalManager,
    ApprovalStatus,
)
from src.security.approved_executor import executar_acao_aprovada
from src.security.policy_engine import Decision, POLICIES


EQUIPAMENTO = "router-borda-sp01"
ACAO = "clear_counters"


class DriverMonitorado:
    def __init__(self):
        self.comandos_executados = []

    def aplicar_remediacao(self, comando):
        self.comandos_executados.append(comando)
        return True


def test_bloqueia_execucao_quando_politica_muda(
    monkeypatch,
):
    manager = ApprovalManager()

    # 1. Cria a solicitação enquanto a ação exige aprovação.
    solicitacao = manager.solicitar_aprovacao(
        equipamento=EQUIPAMENTO,
        acao_id=ACAO,
        solicitante="teste",
        incidente_id="INC-POLITICA-001",
    )

    # 2. Aprova a solicitação.
    manager.aprovar(
        request_id=solicitacao.request_id,
        responsavel="administrador",
        justificativa="Aprovada para teste.",
    )

    assert (
        manager.obter_solicitacao(
            solicitacao.request_id
        ).status
        == ApprovalStatus.APPROVED
    )

    # 3. Altera a política para BLOCK.
    monkeypatch.setitem(
        POLICIES[EQUIPAMENTO],
        ACAO,
        Decision.BLOCK,
    )

    driver = DriverMonitorado()

    # 4. Tenta executar a ação anteriormente aprovada.
    # 5. A execução deve ser recusada.
    with pytest.raises(PermissionError):
        executar_acao_aprovada(
            approval_manager=manager,
            driver=driver,
            request_id=solicitacao.request_id,
            equipamento=EQUIPAMENTO,
            acao_id=ACAO,
        )

    # Nenhum comando pode chegar ao driver.
    assert driver.comandos_executados == []

    # A solicitação não deve ser consumida.
    resultado = manager.obter_solicitacao(
        solicitacao.request_id
    )

    assert resultado.status == ApprovalStatus.APPROVED
