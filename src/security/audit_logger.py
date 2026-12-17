
import json
import logging
import threading
import uuid

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


logger = logging.getLogger("AuditLogger")


class AuditLogger:
    """
    Registra eventos de segurança e execução do Net AI Remediator.

    Os eventos são armazenados em formato JSON Lines:
    um evento por linha, em arquivo .jsonl.
    """

    EVENTOS_PERMITIDOS = {
        "APPROVAL_REQUESTED",
        "APPROVAL_GRANTED",
        "APPROVAL_REJECTED",
        "EXECUTION_ATTEMPTED",
        "EXECUTION_SUCCEEDED",
        "EXECUTION_FAILED",
        "POLICY_BLOCKED",
    }

    def __init__(self, caminho_arquivo: str = "logs/audit.jsonl"):
        self.caminho_arquivo = Path(caminho_arquivo)
        self._lock = threading.RLock()

        self.caminho_arquivo.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

    def registrar_evento(
        self,
        evento: str,
        equipamento: Optional[str] = None,
        incidente_id: Optional[str] = None,
        approval_request_id: Optional[str] = None,
        acao_id: Optional[str] = None,
        responsavel: Optional[str] = None,
        detalhes: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """
        Registra um evento de auditoria.

        Não recebe comandos CLI arbitrários. A identificação da ação
        é feita pelo acao_id do catálogo interno.
        """

        if evento not in self.EVENTOS_PERMITIDOS:
            raise ValueError(
                f"Evento de auditoria não permitido: {evento}"
            )

        registro = {
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "evento": evento,
            "equipamento": equipamento,
            "incidente_id": incidente_id,
            "approval_request_id": approval_request_id,
            "acao_id": acao_id,
            "responsavel": responsavel,
            "detalhes": detalhes or {},
        }

        linha = json.dumps(
            registro,
            ensure_ascii=False,
            default=str,
        )

        with self._lock:
            try:
                with self.caminho_arquivo.open(
                    "a",
                    encoding="utf-8",
                ) as arquivo:
                    arquivo.write(linha + "\n")
                    arquivo.flush()

            except OSError:
                logger.exception(
                    "Falha ao registrar evento de auditoria."
                )
                raise

        return registro

    def listar_eventos(self) -> list[dict[str, Any]]:
        """Retorna os eventos registrados no arquivo."""

        if not self.caminho_arquivo.exists():
            return []

        eventos = []

        with self._lock:
            with self.caminho_arquivo.open(
                "r",
                encoding="utf-8",
            ) as arquivo:
                for numero_linha, linha in enumerate(arquivo, 1):
                    if not linha.strip():
                        continue

                    try:
                        eventos.append(json.loads(linha))
                    except json.JSONDecodeError:
                        logger.warning(
                            "Registro de auditoria inválido na linha %s.",
                            numero_linha,
                        )

        return eventos
