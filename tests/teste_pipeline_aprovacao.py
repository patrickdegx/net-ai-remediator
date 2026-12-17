
import main

from src.core.config import AppConfig
from src.security.approval_manager import ApprovalManager


class DriverMonitorado:
    """Driver falso que registra qualquer tentativa de execução."""

    def __init__(self, resultado=True, erro=None):
        self.comandos_executados = []
        self.resultado = resultado
        self.erro = erro

    def coletar_logs_recentes(self):
        return "Evento de rede simulado."

    def aplicar_remediacao(self, comando):
        self.comandos_executados.append(comando)

        if self.erro:
            raise self.erro

        return self.resultado


class AnalisadorSimulado:
    """Simula a resposta da IA sem depender do Ollama."""

    def __init__(self, acao_id="clear_counters", *args, **kwargs):
        self.acao_id = acao_id

    def analisar_log_rede(self, **kwargs):
        return {
            "diagnostico": "Diagnóstico simulado para teste.",
            "severidade": "MEDIA",
            "acao_id": self.acao_id,
        }


def preparar_pipeline(monkeypatch, driver, approval_manager, acao_id):
    """Prepara o pipeline sem conexões reais com AWS, equipamentos ou Ollama."""

    monkeypatch.setattr(
        main,
        "_instancia_aws_manager",
        lambda config: None,
    )

    monkeypatch.setattr(
        main.NetworkDriverFactory,
        "criar_driver",
        lambda *args, **kwargs: driver,
    )

    monkeypatch.setattr(
        main,
        "NetworkAIAnalyzer",
        lambda *args, **kwargs: AnalisadorSimulado(acao_id),
    )

    return main.executar_pipeline(
        tipo_driver="simulador",
        log_bruto_externo="Evento de rede simulado.",
        equipamento_externo="router-borda-sp01",
        config=AppConfig(),
        approval_manager=approval_manager,
    )


def test_pipeline_cria_aprovacao_sem_executar_comando(monkeypatch):
    driver = DriverMonitorado()
    approval_manager = ApprovalManager()

    incidente = preparar_pipeline(
        monkeypatch,
        driver,
        approval_manager,
        "clear_counters",
    )

    # O incidente deve aguardar aprovação.
    assert incidente.status == "AGUARDANDO_APROVACAO"

    # Deve possuir um ID de solicitação.
    assert incidente.approval_request_id is not None

    # Deve existir uma solicitação pendente.
    solicitacoes = approval_manager.listar_pendentes()

    assert len(solicitacoes) == 1

    solicitacao = solicitacoes[0]

    assert solicitacao.request_id == incidente.approval_request_id
    assert solicitacao.incidente_id == incidente.incidente_id
    assert solicitacao.equipamento == "router-borda-sp01"
    assert solicitacao.acao_id == "clear_counters"
    assert solicitacao.status == "PENDENTE"

    # O comando não pode ter sido executado.
    assert driver.comandos_executados == []


def test_auto_approve_registra_tentativa_e_sucesso(monkeypatch):
    driver = DriverMonitorado(resultado=True)
    approval_manager = ApprovalManager()
    eventos = []

    registrar_original = approval_manager.registrar_evento_auditoria

    def registrar_monitorado(**dados):
        eventos.append(dados["evento"])
        registrar_original(**dados)

    monkeypatch.setattr(
        approval_manager,
        "registrar_evento_auditoria",
        registrar_monitorado,
    )

    incidente = preparar_pipeline(
        monkeypatch,
        driver,
        approval_manager,
        "show_logging",
    )

    assert incidente.status == "REMEDIADO"
    assert driver.comandos_executados == ["show logging"]

    assert eventos == [
        "EXECUTION_ATTEMPTED",
        "EXECUTION_SUCCEEDED",
    ]


def test_auto_approve_registra_tentativa_e_falha(monkeypatch):
    driver = DriverMonitorado(resultado=False)
    approval_manager = ApprovalManager()
    eventos = []

    registrar_original = approval_manager.registrar_evento_auditoria

    def registrar_monitorado(**dados):
        eventos.append(dados["evento"])
        registrar_original(**dados)

    monkeypatch.setattr(
        approval_manager,
        "registrar_evento_auditoria",
        registrar_monitorado,
    )

    incidente = preparar_pipeline(
        monkeypatch,
        driver,
        approval_manager,
        "show_logging",
    )

    assert incidente.status == "FALHA_REMEDIACAO"
    assert driver.comandos_executados == ["show logging"]

    assert eventos == [
        "EXECUTION_ATTEMPTED",
        "EXECUTION_FAILED",
    ]


def test_auto_approve_impede_execucao_se_auditoria_falhar(monkeypatch):
    driver = DriverMonitorado()
    approval_manager = ApprovalManager()
    eventos = []

    def falhar_auditoria(**dados):
        eventos.append(dados["evento"])

        if dados["evento"] == "EXECUTION_ATTEMPTED":
            raise OSError("Falha simulada na auditoria.")

    monkeypatch.setattr(
        approval_manager,
        "registrar_evento_auditoria",
        falhar_auditoria,
    )

    incidente = preparar_pipeline(
        monkeypatch,
        driver,
        approval_manager,
        "show_logging",
    )

    assert incidente.status == "FALHA_AUDITORIA"

    # A falha de auditoria deve impedir a execução.
    assert driver.comandos_executados == []

    # Nenhum evento de sucesso ou falha de execução deve ser registrado.
    assert eventos == ["EXECUTION_ATTEMPTED"]
