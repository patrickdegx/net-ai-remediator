
import logging

from src.security.approval_manager import ApprovalManager

logger = logging.getLogger("ApprovedExecutor")


def executar_acao_aprovada(
    approval_manager: ApprovalManager,
    driver,
    request_id: str,
    equipamento: str,
    acao_id: str,
) -> bool:
    """
    Executa uma ação somente após validar e consumir
    uma aprovação humana correspondente.

    Registra a tentativa e o resultado da execução.
    """

    # Reserva a aprovação atomicamente antes da execução.
    solicitacao = approval_manager.iniciar_execucao(
        request_id=request_id,
        equipamento=equipamento,
        acao_id=acao_id,
    )

    # Registra a tentativa antes de chamar o driver.
    try:
        approval_manager.registrar_evento_auditoria(
            evento="EXECUTION_ATTEMPTED",
            equipamento=equipamento,
            incidente_id=solicitacao.incidente_id,
            approval_request_id=request_id,
            acao_id=acao_id,
            responsavel=solicitacao.responsavel,
            detalhes={
                "status": "EM_EXECUCAO",
            },
        )
    except Exception:
        logger.exception(
            "Não foi possível registrar a tentativa de execução. "
            "A ação não será executada | Solicitação=%s",
            request_id,
        )

        approval_manager.finalizar_execucao(
            request_id=request_id,
            sucesso=False,
            justificativa="Falha ao registrar auditoria antes da execução.",
        )
        raise

    try:
        sucesso = bool(
            driver.aplicar_remediacao(solicitacao.comando)
        )

        justificativa = (
            None
            if sucesso
            else "O driver informou falha na execução."
        )

    except Exception as exc:
        sucesso = False
        justificativa = f"Erro de execução: {exc}"

        logger.exception(
            "Erro durante execução aprovada | Solicitação=%s",
            request_id,
        )

    # Atualiza o estado da solicitação.
    approval_manager.finalizar_execucao(
        request_id=request_id,
        sucesso=sucesso,
        justificativa=justificativa,
    )

    # Registra o resultado final.
    evento_final = (
        "EXECUTION_SUCCEEDED"
        if sucesso
        else "EXECUTION_FAILED"
    )

    try:
        approval_manager.registrar_evento_auditoria(
            evento=evento_final,
            equipamento=equipamento,
            incidente_id=solicitacao.incidente_id,
            approval_request_id=request_id,
            acao_id=acao_id,
            responsavel=solicitacao.responsavel,
            detalhes={
                "status": (
                    "EXECUTADA"
                    if sucesso
                    else "FALHA_EXECUCAO"
                ),
                "justificativa": justificativa,
            },
        )
    except Exception:
        # A execução já aconteceu. Não podemos desfazê-la
        # nem alterar seu resultado por uma falha posterior de auditoria.
        logger.exception(
            "Falha ao registrar resultado da execução na auditoria | "
            "Solicitação=%s",
            request_id,
        )

    if sucesso:
        logger.info(
            "Ação aprovada executada | Equipamento=%s | Ação=%s",
            equipamento,
            acao_id,
        )
    else:
        logger.error(
            "Falha na execução | Equipamento=%s | Ação=%s",
            equipamento,
            acao_id,
        )

    return sucesso
