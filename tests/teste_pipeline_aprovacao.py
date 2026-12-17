
import main

from src.core.config import AppConfig
from src.security.approval_manager import ApprovalManager


class DriverMonitorado:
    """Driver falso que registra qualquer tentativa de execução."""

    def __init__(self):
        self.comandos_executados = []

    def coletar_logs_recentes(self):
        return "Evento BGP simulado."

    def aplicar_remediacao(self, comando):
        self.comandos_executados.append(comando)
        return True


class AnalisadorSimulado:
    """Simula a resposta da IA sem depender do Ollama."""

    def __init__(self, *args, **kwargs):
        pass

    def analisar_log_rede(self, **kwargs):
        return {
            "diagnostico": "Contadores do equipamento precisam ser verificados.",
            "severidade": "MEDIA",
            "acao_id": "clear_counters",
        }


def test_pipeline_cria_aprovacao_sem_executar_comando(monkeypatch):
    driver = DriverMonitorado()
    approval_manager = ApprovalManager()

    # Impede qualquer conexão real com AWS ou LocalStack.
    monkeypatch.setattr(
        main,
        "_instancia_aws_manager",
        lambda config: None,
    )

    # Substitui a fábrica pelo driver monitorado.
    monkeypatch.setattr(
        main.NetworkDriverFactory,
        "criar_driver",
        lambda *args, **kwargs: driver,
    )

    # Substitui Ollama pela resposta controlada do teste.
    monkeypatch.setattr(
        main,
        "NetworkAIAnalyzer",
        AnalisadorSimulado,
    )

    incidente = main.executar_pipeline(
        tipo_driver="simulador",
        log_bruto_externo="Evento BGP simulado.",
        equipamento_externo="router-borda-sp01",
        config=AppConfig(),
        approval_manager=approval_manager,
    )

    # 1. O incidente deve aguardar aprovação.
    assert incidente.status == "AGUARDANDO_APROVACAO"

    # 2. O incidente deve possuir um ID de solicitação.
    assert incidente.approval_request_id is not None

    # 3. Deve existir uma solicitação pendente.
    solicitacoes = approval_manager.listar_pendentes()

    assert len(solicitacoes) == 1

    solicitacao = solicitacoes[0]

    assert solicitacao.request_id == incidente.approval_request_id
    assert solicitacao.incidente_id == incidente.incidente_id
    assert solicitacao.equipamento == "router-borda-sp01"
    assert solicitacao.acao_id == "clear_counters"
    assert solicitacao.status == "PENDENTE"

    # 4. O comando não pode ter sido executado.
    assert driver.comandos_executados == []
