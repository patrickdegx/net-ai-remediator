
import pytest

import main

from src.security.approval_manager import (
    ApprovalManager,
    ApprovalStatus,
)


EQUIPAMENTO = "router-borda-sp01"
ACAO = "clear_counters"


class DriverMonitorado:
    def __init__(self, nome_equipamento):
        self.nome_equipamento = nome_equipamento
        self.comandos_executados = []

    def aplicar_remediacao(self, comando):
        self.comandos_executados.append(comando)
        return True


def criar_solicitacao_aprovada(manager):
    solicitacao = manager.solicitar_aprovacao(
        equipamento=EQUIPAMENTO,
        acao_id=ACAO,
        solicitante="teste",
        incidente_id="INC-TESTE-001",
    )

    manager.aprovar(
        request_id=solicitacao.request_id,
        responsavel="administrador",
        justificativa="Teste de execução autorizada.",
    )

    return solicitacao


def configurar_driver_simulado(monkeypatch, driver):
    def criar_driver(tipo_driver, **kwargs):
        return driver

    monkeypatch.setattr(
        main.NetworkDriverFactory,
        "criar_driver",
        criar_driver,
    )


def test_executa_acao_apos_aprovacao(monkeypatch):
    manager = ApprovalManager()
    solicitacao = criar_solicitacao_aprovada(manager)

    driver = DriverMonitorado(EQUIPAMENTO)
    configurar_driver_simulado(monkeypatch, driver)

    sucesso = main.executar_solicitacao_aprovada(
        request_id=solicitacao.request_id,
        approval_manager=manager,
        tipo_driver="simulador",
    )

    resultado = manager.obter_solicitacao(
        solicitacao.request_id
    )

    assert sucesso is True
    assert len(driver.comandos_executados) == 1
    assert driver.comandos_executados[0] == solicitacao.comando
    assert resultado.status == ApprovalStatus.EXECUTED


def test_nao_executa_solicitacao_pendente(monkeypatch):
    manager = ApprovalManager()

    solicitacao = manager.solicitar_aprovacao(
        equipamento=EQUIPAMENTO,
        acao_id=ACAO,
        solicitante="teste",
    )

    def driver_nao_deve_ser_criado(*args, **kwargs):
        pytest.fail("Driver não deveria ser criado para solicitação pendente.")

    monkeypatch.setattr(
        main.NetworkDriverFactory,
        "criar_driver",
        driver_nao_deve_ser_criado,
    )

    with pytest.raises(PermissionError):
        main.executar_solicitacao_aprovada(
            request_id=solicitacao.request_id,
            approval_manager=manager,
        )

    assert (
        manager.obter_solicitacao(solicitacao.request_id).status
        == ApprovalStatus.PENDING
    )


def test_nao_executa_solicitacao_rejeitada(monkeypatch):
    manager = ApprovalManager()

    solicitacao = manager.solicitar_aprovacao(
        equipamento=EQUIPAMENTO,
        acao_id=ACAO,
        solicitante="teste",
    )

    manager.rejeitar(
        request_id=solicitacao.request_id,
        responsavel="administrador",
        justificativa="Ação não autorizada.",
    )

    def driver_nao_deve_ser_criado(*args, **kwargs):
        pytest.fail("Driver não deveria ser criado para solicitação rejeitada.")

    monkeypatch.setattr(
        main.NetworkDriverFactory,
        "criar_driver",
        driver_nao_deve_ser_criado,
    )

    with pytest.raises(PermissionError):
        main.executar_solicitacao_aprovada(
            request_id=solicitacao.request_id,
            approval_manager=manager,
        )

    assert (
        manager.obter_solicitacao(solicitacao.request_id).status
        == ApprovalStatus.REJECTED
    )


def test_nao_permite_reutilizar_aprovacao(monkeypatch):
    manager = ApprovalManager()
    solicitacao = criar_solicitacao_aprovada(manager)

    driver = DriverMonitorado(EQUIPAMENTO)
    configurar_driver_simulado(monkeypatch, driver)

    primeira_execucao = main.executar_solicitacao_aprovada(
        request_id=solicitacao.request_id,
        approval_manager=manager,
    )

    assert primeira_execucao is True
    assert len(driver.comandos_executados) == 1

    with pytest.raises(PermissionError):
        main.executar_solicitacao_aprovada(
            request_id=solicitacao.request_id,
            approval_manager=manager,
        )

    assert len(driver.comandos_executados) == 1

    assert (
        manager.obter_solicitacao(solicitacao.request_id).status
        == ApprovalStatus.EXECUTED
    )


def test_registra_falha_de_execucao(monkeypatch):
    manager = ApprovalManager()
    solicitacao = criar_solicitacao_aprovada(manager)

    class DriverComFalha:
        def aplicar_remediacao(self, comando):
            return False

    driver = DriverComFalha()
    configurar_driver_simulado(monkeypatch, driver)

    sucesso = main.executar_solicitacao_aprovada(
        request_id=solicitacao.request_id,
        approval_manager=manager,
    )

    resultado = manager.obter_solicitacao(
        solicitacao.request_id
    )

    assert sucesso is False
    assert resultado.status == ApprovalStatus.EXECUTION_FAILED
