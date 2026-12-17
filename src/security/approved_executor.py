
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
    """

    # Reserva a aprovação atomicamente antes da execução.
    solicitacao = approval_manager.iniciar_execucao(
        request_id=request_id,
        equipamento=equipamento,
        acao_id=acao_id,
    )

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

    # Finaliza a solicitação fora do bloco de execução.
    approval_manager.finalizar_execucao(
        request_id=request_id,
        sucesso=sucesso,
        justificativa=justificativa,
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
