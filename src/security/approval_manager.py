
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum
from threading import RLock
from typing import Dict, List, Optional
from uuid import uuid4

from src.security.audit_logger import AuditLogger
from src.security.policy_engine import (
    Decision,
    avaliar_acao,
    obter_comando,
)


class ApprovalStatus(str, Enum):
    PENDING = "PENDENTE"
    APPROVED = "APROVADA"
    REJECTED = "REJEITADA"
    EXECUTING = "EM_EXECUCAO"
    EXECUTED = "EXECUTADA"
    EXECUTION_FAILED = "FALHA_EXECUCAO"


@dataclass(frozen=True)
class ApprovalRequest:
    request_id: str
    incidente_id: Optional[str]
    equipamento: str
    acao_id: str
    comando: str
    solicitante: str
    status: ApprovalStatus
    criado_em: str
    atualizado_em: str
    responsavel: Optional[str] = None
    justificativa: Optional[str] = None


class ApprovalManager:
    """
    Gerencia solicitações de aprovação humana,
    controla o ciclo de execução autorizado
    e registra os eventos de auditoria.
    """

    def __init__(
        self,
        audit_logger: Optional[AuditLogger] = None,
    ) -> None:
        self._solicitacoes: Dict[str, ApprovalRequest] = {}
        self._lock = RLock()
        self.audit_logger = audit_logger or AuditLogger()

    @staticmethod
    def _agora() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _validar_texto(valor: str, campo: str) -> str:
        if not isinstance(valor, str) or not valor.strip():
            raise ValueError(f"{campo} é obrigatório.")

        return valor.strip()

    def registrar_evento_auditoria(self, **dados):
        """Centraliza o acesso ao logger utilizado pelo manager."""
        return self.audit_logger.registrar_evento(**dados)

    def solicitar_aprovacao(
        self,
        equipamento: str,
        acao_id: str,
        solicitante: str,
        incidente_id: Optional[str] = None,
    ) -> ApprovalRequest:

        equipamento = self._validar_texto(equipamento, "Equipamento")
        acao_id = self._validar_texto(acao_id, "Ação")
        solicitante = self._validar_texto(solicitante, "Solicitante")

        if incidente_id is not None:
            incidente_id = self._validar_texto(incidente_id, "Incidente")

        decisao = avaliar_acao(equipamento, acao_id)

        if decisao == Decision.BLOCK:
            raise PermissionError(
                "Ação bloqueada pela política. "
                "Não é possível solicitar aprovação."
            )

        if decisao == Decision.AUTO_APPROVE:
            raise ValueError(
                "Esta ação já está autorizada automaticamente."
            )

        if decisao != Decision.REQUIRE_APPROVAL:
            raise PermissionError("Decisão de política não reconhecida.")

        comando = obter_comando(acao_id)

        if comando is None:
            raise PermissionError("Ação sem comando autorizado no catálogo.")

        agora = self._agora()

        solicitacao = ApprovalRequest(
            request_id=str(uuid4()),
            incidente_id=incidente_id,
            equipamento=equipamento,
            acao_id=acao_id,
            comando=comando,
            solicitante=solicitante,
            status=ApprovalStatus.PENDING,
            criado_em=agora,
            atualizado_em=agora,
        )

        with self._lock:
            self.registrar_evento_auditoria(
                evento="APPROVAL_REQUESTED",
                equipamento=equipamento,
                incidente_id=incidente_id,
                approval_request_id=solicitacao.request_id,
                acao_id=acao_id,
                responsavel=solicitante,
                detalhes={"status": ApprovalStatus.PENDING.value},
            )

            self._solicitacoes[solicitacao.request_id] = solicitacao

        return solicitacao

    def aprovar(
        self,
        request_id: str,
        responsavel: str,
        justificativa: Optional[str] = None,
    ) -> ApprovalRequest:

        responsavel = self._validar_texto(responsavel, "Responsável")

        if justificativa is not None:
            justificativa = self._validar_texto(
                justificativa,
                "Justificativa",
            )

        with self._lock:
            solicitacao = self._obter_solicitacao(request_id)

            if solicitacao.status != ApprovalStatus.PENDING:
                raise ValueError(
                    "Somente solicitações pendentes podem ser aprovadas."
                )

            decisao_atual = avaliar_acao(
                solicitacao.equipamento,
                solicitacao.acao_id,
            )

            if decisao_atual != Decision.REQUIRE_APPROVAL:
                raise PermissionError(
                    "A política mudou ou não permite mais esta aprovação."
                )

            comando_atual = obter_comando(solicitacao.acao_id)

            if comando_atual != solicitacao.comando:
                raise PermissionError(
                    "O comando associado à solicitação foi alterado."
                )

            atualizada = replace(
                solicitacao,
                status=ApprovalStatus.APPROVED,
                atualizado_em=self._agora(),
                responsavel=responsavel,
                justificativa=justificativa,
            )

            self.registrar_evento_auditoria(
                evento="APPROVAL_GRANTED",
                equipamento=solicitacao.equipamento,
                incidente_id=solicitacao.incidente_id,
                approval_request_id=request_id,
                acao_id=solicitacao.acao_id,
                responsavel=responsavel,
                detalhes={
                    "status": ApprovalStatus.APPROVED.value,
                    "justificativa": justificativa,
                },
            )

            self._solicitacoes[request_id] = atualizada
            return atualizada

    def rejeitar(
        self,
        request_id: str,
        responsavel: str,
        justificativa: Optional[str] = None,
    ) -> ApprovalRequest:

        responsavel = self._validar_texto(responsavel, "Responsável")

        if justificativa is not None:
            justificativa = self._validar_texto(
                justificativa,
                "Justificativa",
            )

        with self._lock:
            solicitacao = self._obter_solicitacao(request_id)

            if solicitacao.status != ApprovalStatus.PENDING:
                raise ValueError(
                    "Somente solicitações pendentes podem ser rejeitadas."
                )

            atualizada = replace(
                solicitacao,
                status=ApprovalStatus.REJECTED,
                atualizado_em=self._agora(),
                responsavel=responsavel,
                justificativa=justificativa,
            )

            self.registrar_evento_auditoria(
                evento="APPROVAL_REJECTED",
                equipamento=solicitacao.equipamento,
                incidente_id=solicitacao.incidente_id,
                approval_request_id=request_id,
                acao_id=solicitacao.acao_id,
                responsavel=responsavel,
                detalhes={
                    "status": ApprovalStatus.REJECTED.value,
                    "justificativa": justificativa,
                },
            )

            self._solicitacoes[request_id] = atualizada
            return atualizada

    def obter_solicitacao(
        self,
        request_id: str,
    ) -> ApprovalRequest:
        with self._lock:
            return self._obter_solicitacao(request_id)

    def listar_pendentes(self) -> List[ApprovalRequest]:
        with self._lock:
            return [
                solicitacao
                for solicitacao in self._solicitacoes.values()
                if solicitacao.status == ApprovalStatus.PENDING
            ]

    def listar_todas(self) -> List[ApprovalRequest]:
        with self._lock:
            return list(self._solicitacoes.values())

    def verificar_aprovacao(
        self,
        request_id: str,
        equipamento: str,
        acao_id: str,
    ) -> bool:

        with self._lock:
            solicitacao = self._obter_solicitacao(request_id)

            if solicitacao.status != ApprovalStatus.APPROVED:
                return False

            if solicitacao.equipamento != equipamento:
                return False

            if solicitacao.acao_id != acao_id:
                return False

            if avaliar_acao(equipamento, acao_id) != Decision.REQUIRE_APPROVAL:
                return False

            return obter_comando(acao_id) == solicitacao.comando

    def iniciar_execucao(
        self,
        request_id: str,
        equipamento: str,
        acao_id: str,
    ) -> ApprovalRequest:
        """
        Reserva atomicamente uma aprovação para execução.
        Uma solicitação só pode ser consumida uma vez.
        """

        with self._lock:
            solicitacao = self._obter_solicitacao(request_id)

            if solicitacao.status != ApprovalStatus.APPROVED:
                raise PermissionError(
                    "A solicitação não está aprovada ou já foi utilizada."
                )

            if solicitacao.equipamento != equipamento:
                raise PermissionError(
                    "Equipamento não corresponde à aprovação."
                )

            if solicitacao.acao_id != acao_id:
                raise PermissionError(
                    "Ação não corresponde à aprovação."
                )

            if avaliar_acao(equipamento, acao_id) != Decision.REQUIRE_APPROVAL:
                raise PermissionError(
                    "A política atual não permite esta execução."
                )

            comando_atual = obter_comando(acao_id)

            if comando_atual is None or comando_atual != solicitacao.comando:
                raise PermissionError(
                    "Comando não corresponde ao catálogo autorizado."
                )

            atualizada = replace(
                solicitacao,
                status=ApprovalStatus.EXECUTING,
                atualizado_em=self._agora(),
            )

            self._solicitacoes[request_id] = atualizada
            return atualizada

    def finalizar_execucao(
        self,
        request_id: str,
        sucesso: bool,
        justificativa: Optional[str] = None,
    ) -> ApprovalRequest:
        """Registra o resultado de uma execução previamente reservada."""

        with self._lock:
            solicitacao = self._obter_solicitacao(request_id)

            if solicitacao.status != ApprovalStatus.EXECUTING:
                raise ValueError(
                    "A solicitação não está em estado de execução."
                )

            status_final = (
                ApprovalStatus.EXECUTED
                if sucesso
                else ApprovalStatus.EXECUTION_FAILED
            )

            atualizada = replace(
                solicitacao,
                status=status_final,
                atualizado_em=self._agora(),
                justificativa=justificativa or solicitacao.justificativa,
            )

            self._solicitacoes[request_id] = atualizada
            return atualizada

    def _obter_solicitacao(
        self,
        request_id: str,
    ) -> ApprovalRequest:

        if not isinstance(request_id, str) or not request_id.strip():
            raise ValueError("ID da solicitação é obrigatório.")

        solicitacao = self._solicitacoes.get(request_id)

        if solicitacao is None:
            raise KeyError(
                f"Solicitação '{request_id}' não encontrada."
            )

        return solicitacao
