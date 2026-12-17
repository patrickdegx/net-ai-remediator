
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Lock

from src.security.approval_manager import (
    ApprovalManager,
    ApprovalStatus,
)
from src.security.approved_executor import executar_acao_aprovada


EQUIPAMENTO = "router-borda-sp01"
ACAO = "clear_counters"


class DriverMonitorado:
    def __init__(self):
        self.comandos_executados = []
        self.lock = Lock()

    def aplicar_remediacao(self, comando):
        with self.lock:
            self.comandos_executados.append(comando)
        return True


def test_duas_requisicoes_nao_executam_a_mesma_aprovacao():
    manager = ApprovalManager()

    solicitacao = manager.solicitar_aprovacao(
        equipamento=EQUIPAMENTO,
        acao_id=ACAO,
        solicitante="teste",
        incidente_id="INC-CONCORRENCIA-001",
    )

    manager.aprovar(
        request_id=solicitacao.request_id,
        responsavel="administrador",
        justificativa="Teste de concorrência.",
    )

    driver = DriverMonitorado()
    barreira = Barrier(2)

    def tentar_executar():
        barreira.wait()

        try:
            return executar_acao_aprovada(
                approval_manager=manager,
                driver=driver,
                request_id=solicitacao.request_id,
                equipamento=EQUIPAMENTO,
                acao_id=ACAO,
            )
        except PermissionError:
            return "BLOQUEADA"

    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(executor.map(
            lambda _: tentar_executar(),
            range(2),
        ))

    assert resultados.count(True) == 1
    assert resultados.count("BLOQUEADA") == 1

    assert len(driver.comandos_executados) == 1
    assert driver.comandos_executados[0] == solicitacao.comando

    resultado = manager.obter_solicitacao(
        solicitacao.request_id
    )

    assert resultado.status == ApprovalStatus.EXECUTED
