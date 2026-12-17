
import argparse
import json
import logging
import os
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from src.ai.analyzer import NetworkAIAnalyzer
from src.cloud.aws_client import AWSManager
from src.core.config import AppConfig
from src.core.models import DiagnosticoIA, IncidenteRede
from src.network.drivers import NetworkDriverFactory
from src.triggers.event_trigger import SyslogUDPServer, WebhookEventServer
from src.security.policy_engine import Decision, avaliar_acao, obter_comando
from src.security.approval_manager import (
    ApprovalManager,
    ApprovalStatus,
)
from src.security.approved_executor import executar_acao_aprovada


def configurar_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def _instancia_aws_manager(config: AppConfig) -> Optional[AWSManager]:
    try:
        aws = AWSManager(
            endpoint_url=config.localstack_endpoint,
            region_name=config.aws_region,
        )
        aws.criar_tabela_incidentes(config.dynamodb_table)
        return aws
    except Exception as exc:
        logger = logging.getLogger("MainPipeline")
        logger.warning(f"AWSManager indisponível nesta execução: {exc}")
        return None


def _preparar_aws_manager(config: AppConfig) -> Optional[AWSManager]:
    logger = logging.getLogger("MainPipeline")
    aws = _instancia_aws_manager(config)

    if aws is None:
        return None

    try:
        aws.criar_bucket(config.s3_bucket)
        aws.criar_fila(config.sqs_queue_name)
        aws.criar_topico_alertas(config.sns_topic_name)
    except Exception as exc:
        logger.warning(
            f"Falha ao preparar recursos base na AWS/LocalStack: {exc}"
        )

    return aws


def executar_pipeline(
    tipo_driver: str = "simulador",
    log_bruto_externo: Optional[str] = None,
    equipamento_externo: Optional[str] = None,
    ip_equipamento: Optional[str] = None,
    device_type: str = "cisco_ios",
    secret_name: Optional[str] = None,
    aws_manager: Optional[AWSManager] = None,
    config: Optional[AppConfig] = None,
    approval_manager: Optional[ApprovalManager] = None,
) -> IncidenteRede:

    logger = logging.getLogger("MainPipeline")
    cfg = config if config is not None else AppConfig()

    approvals = (
        approval_manager
        if approval_manager is not None
        else ApprovalManager()
    )

    logger.info(
        f"Iniciando pipeline | Endpoint LocalStack: {cfg.localstack_endpoint}"
    )

    aws: Optional[AWSManager] = (
        aws_manager
        if aws_manager is not None
        else _instancia_aws_manager(cfg)
    )

    nome_eq_inicial = (
        equipamento_externo or "router-borda-sp01"
    ).strip() or "router-borda-sp01"

    driver_normalizado = tipo_driver.strip().lower()

    if driver_normalizado == "netmiko":
        segredo_resolvido = (
            secret_name or os.getenv("ROUTER_SECRET_NAME")
        )

        driver = NetworkDriverFactory.criar_driver(
            tipo_driver,
            nome_equipamento=nome_eq_inicial,
            ip=ip_equipamento,
            device_type=device_type,
            secret_name=segredo_resolvido,
            aws_manager=aws,
        )
    else:
        driver = NetworkDriverFactory.criar_driver(
            tipo_driver,
            nome_equipamento=nome_eq_inicial,
        )

    if log_bruto_externo and log_bruto_externo.strip():
        log_bruto = log_bruto_externo.strip()
        equipamento = nome_eq_inicial
    else:
        log_bruto = driver.coletar_logs_recentes()
        equipamento = getattr(
            driver,
            "nome_equipamento",
            nome_eq_inicial,
        )

    cli_estruturada = None
    dados_cli_parseados = []

    if (
        hasattr(driver, "coletar_cli_estruturada")
        and callable(driver.coletar_cli_estruturada)
    ):
        try:
            cli_estruturada = driver.coletar_cli_estruturada()
            dados_cli_parseados = (
                cli_estruturada.get("parsed_data") or []
            )
        except Exception as exc:
            logger.warning(
                f"Falha ao coletar/parsear CLI estruturada: {exc}"
            )

    if dados_cli_parseados:
        cli_json_formatado = json.dumps(
            dados_cli_parseados,
            ensure_ascii=False,
            indent=2,
        )

        contexto_analise_ia = (
            f"{log_bruto}\n\n"
            f"[SAÍDA CLI ESTRUTURADA - TEXTFSM (JSON)]\n"
            f"{cli_json_formatado}"
        )

    elif cli_estruturada and cli_estruturada.get("raw_output"):
        contexto_analise_ia = (
            f"{log_bruto}\n\n"
            f"[SAÍDA CLI BRUTA "
            f"({cli_estruturada.get('comando', 'CLI')})]\n"
            f"{cli_estruturada['raw_output']}"
        )

    else:
        contexto_analise_ia = log_bruto

    agora_local = datetime.now().astimezone()

    incidente_id = (
        f"INC-{agora_local.strftime('%Y%m%d-%H%M%S')}-"
        f"{uuid.uuid4().hex[:6].upper()}"
    )

    incidente = IncidenteRede(
        incidente_id=incidente_id,
        equipamento=equipamento,
        severidade="PENDENTE",
        diagnostico="",
        acao_id=None,
        status="COLETADO",
    )

    historico_recente = None

    if aws is not None:
        try:
            historico_recente = aws.buscar_historico_equipamento(
                table_name=cfg.dynamodb_table,
                equipamento=incidente.equipamento,
                limite=5,
            )
        except Exception as exc:
            logger.warning(
                "Consulta de histórico no DynamoDB não concluída: "
                f"{exc}"
            )

    analyzer = NetworkAIAnalyzer(
        modelo=cfg.ollama_model,
        ollama_url=cfg.ollama_url,
    )

    resultado_ia = analyzer.analisar_log_rede(
        log_bruto=contexto_analise_ia,
        equipamento=incidente.equipamento,
        historico_recente=historico_recente or None,
    )

    diagnostico_obj = DiagnosticoIA(
        diagnostico=resultado_ia.get(
            "diagnostico",
            "Sem diagnóstico detalhado.",
        ),
        severidade=resultado_ia.get("severidade", "MEDIA"),
        acao_id=resultado_ia.get("acao_id"),
    )

    incidente.diagnostico = diagnostico_obj.diagnostico
    incidente.severidade = diagnostico_obj.severidade
    incidente.acao_id = diagnostico_obj.acao_id
    incidente.status = "ANALISADO"

    decisao = None
    comando = None

    if incidente.acao_id is None:
        incidente.status = "SEM_ACAO"
        decisao = "SEM_ACAO"

    else:
        decisao = avaliar_acao(
            incidente.equipamento,
            incidente.acao_id,
        )

        if decisao == Decision.AUTO_APPROVE:
            comando = obter_comando(incidente.acao_id)

            if comando is None:
                decisao = Decision.BLOCK
                incidente.status = "BLOQUEADO"

                approvals.registrar_evento_auditoria(
                    evento="POLICY_BLOCKED",
                    equipamento=incidente.equipamento,
                    incidente_id=incidente.incidente_id,
                    acao_id=incidente.acao_id,
                    detalhes={
                        "motivo": (
                            "Ação sem comando autorizado no catálogo."
                        ),
                    },
                )

            else:
                # Registra a tentativa antes de executar qualquer comando.
                try:
                    approvals.registrar_evento_auditoria(
                        evento="EXECUTION_ATTEMPTED",
                        equipamento=incidente.equipamento,
                        incidente_id=incidente.incidente_id,
                        acao_id=incidente.acao_id,
                        responsavel="pipeline",
                        detalhes={
                            "origem": "AUTO_APPROVE",
                            "comando": comando,
                        },
                    )

                except Exception:
                    logger.exception(
                        "Falha ao registrar auditoria antes da execução. "
                        "Comando não será executado. Incidente=%s",
                        incidente.incidente_id,
                    )
                    incidente.status = "FALHA_AUDITORIA"

                else:
                    sucesso = False
                    justificativa = None

                    try:
                        sucesso = bool(
                            driver.aplicar_remediacao(comando)
                        )

                        if not sucesso:
                            justificativa = (
                                "O driver informou falha na execução."
                            )

                    except Exception as exc:
                        justificativa = f"Erro de execução: {exc}"

                        logger.exception(
                            "Falha ao executar ação automática. "
                            "Incidente=%s",
                            incidente.incidente_id,
                        )

                    incidente.status = (
                        "REMEDIADO"
                        if sucesso
                        else "FALHA_REMEDIACAO"
                    )

                    # Registra o resultado da execução.
                    try:
                        approvals.registrar_evento_auditoria(
                            evento=(
                                "EXECUTION_SUCCEEDED"
                                if sucesso
                                else "EXECUTION_FAILED"
                            ),
                            equipamento=incidente.equipamento,
                            incidente_id=incidente.incidente_id,
                            acao_id=incidente.acao_id,
                            responsavel="pipeline",
                            detalhes={
                                "origem": "AUTO_APPROVE",
                                "comando": comando,
                                "status": incidente.status,
                                "justificativa": justificativa,
                            },
                        )

                    except Exception:
                        logger.exception(
                            "Falha ao registrar resultado da execução "
                            "na auditoria. Incidente=%s",
                            incidente.incidente_id,
                        )

        elif decisao == Decision.REQUIRE_APPROVAL:
            try:
                solicitacao = approvals.solicitar_aprovacao(
                    equipamento=incidente.equipamento,
                    acao_id=incidente.acao_id,
                    solicitante="pipeline",
                    incidente_id=incidente.incidente_id,
                )

                incidente.approval_request_id = solicitacao.request_id
                incidente.status = "AGUARDANDO_APROVACAO"

                logger.info(
                    "Solicitação de aprovação criada | "
                    "Incidente=%s | Solicitação=%s",
                    incidente.incidente_id,
                    solicitacao.request_id,
                )

            except Exception:
                logger.exception(
                    "Falha ao criar solicitação de aprovação "
                    "para o incidente %s",
                    incidente.incidente_id,
                )
                incidente.status = "FALHA_SOLICITACAO_APROVACAO"

        else:
            incidente.status = "BLOQUEADO"

            approvals.registrar_evento_auditoria(
                evento="POLICY_BLOCKED",
                equipamento=incidente.equipamento,
                incidente_id=incidente.incidente_id,
                acao_id=incidente.acao_id,
                detalhes={
                    "motivo": "Ação bloqueada pelo Policy Engine.",
                    "decisao": (
                        decisao.value
                        if isinstance(decisao, Decision)
                        else str(decisao)
                    ),
                },
            )

    logger.info(
        "Política avaliada | Incidente=%s | Ação=%s | "
        "Decisão=%s | Status=%s | Solicitação=%s",
        incidente.incidente_id,
        incidente.acao_id,
        (
            decisao.value
            if isinstance(decisao, Decision)
            else decisao
        ),
        incidente.status,
        incidente.approval_request_id,
    )

    # Integração AWS/LocalStack.
    if aws is not None:
        try:
            aws.criar_bucket(cfg.s3_bucket)
            queue_url = aws.criar_fila(cfg.sqs_queue_name)
            topic_arn = aws.criar_topico_alertas(
                cfg.sns_topic_name
            )

            decisao_texto = (
                decisao.value
                if isinstance(decisao, Decision)
                else decisao
            )

            payload_relatorio = {
                "incidente_id": incidente.incidente_id,
                "equipamento": incidente.equipamento,
                "severidade": incidente.severidade,
                "diagnostico": incidente.diagnostico,
                "acao_id": incidente.acao_id,
                "decisao": decisao_texto,
                "status": incidente.status,
                "approval_request_id": incidente.approval_request_id,
            }

            if dados_cli_parseados:
                payload_relatorio["cli_estruturada"] = (
                    dados_cli_parseados
                )

            s3_key = f"relatorios/{incidente.incidente_id}.json"

            relatorio_json = json.dumps(
                payload_relatorio,
                ensure_ascii=False,
                indent=2,
            )

            if aws.enviar_conteudo_texto(
                conteudo=relatorio_json,
                bucket_name=cfg.s3_bucket,
                object_name=s3_key,
                content_type="application/json",
            ):
                incidente.s3_key = s3_key

            aws.registrar_incidente(
                table_name=cfg.dynamodb_table,
                incidente_id=incidente.incidente_id,
                equipamento=incidente.equipamento,
                severidade=incidente.severidade,
                diagnostico_ia=incidente.diagnostico,
                s3_key=incidente.s3_key or "",
                status=incidente.status,
            )

            if queue_url:
                aws.enviar_alerta_fila(
                    queue_url,
                    {
                        "incidente_id": incidente.incidente_id,
                        "equipamento": incidente.equipamento,
                        "severidade": incidente.severidade,
                        "s3_key": incidente.s3_key,
                        "acao_id": incidente.acao_id,
                        "decisao": decisao_texto,
                        "status": incidente.status,
                        "approval_request_id": incidente.approval_request_id,
                    },
                )

            severidade_normalizada = (
                incidente.severidade.strip().upper()
            )

            if (
                topic_arn
                and severidade_normalizada in ("ALTA", "CRITICA")
            ):
                aws.disparar_alerta_critico(
                    topic_arn=topic_arn,
                    assunto=(
                        f"[{severidade_normalizada}] "
                        f"{incidente.equipamento} - "
                        f"{incidente.incidente_id}"
                    ),
                    mensagem=(
                        f"Diagnóstico: {incidente.diagnostico}\n"
                        f"Ação identificada: {incidente.acao_id}\n"
                        f"Decisão da política: {decisao_texto}\n"
                        f"Status: {incidente.status}\n"
                        f"Solicitação: {incidente.approval_request_id}"
                    ),
                )

            else:
                logger.info(
                    "Notificação SNS não disparada "
                    f"(severidade='{severidade_normalizada}'; "
                    "alerta configurado apenas para ALTA/CRITICA)."
                )

        except Exception as exc:
            logger.warning(
                "Integração AWS/LocalStack não concluída: "
                f"{exc}"
            )

    logger.info(
        "Incidente %s finalizado com status: %s",
        incidente.incidente_id,
        incidente.status,
    )

    return incidente


def executar_solicitacao_aprovada(
    request_id: str,
    approval_manager: ApprovalManager,
    tipo_driver: str = "simulador",
    ip_equipamento: Optional[str] = None,
    device_type: str = "cisco_ios",
    secret_name: Optional[str] = None,
    aws_manager: Optional[AWSManager] = None,
) -> bool:
    """
    Executa uma solicitação previamente aprovada.

    Equipamento e ação são recuperados da própria solicitação,
    nunca recebidos de uma entrada externa.
    """

    logger = logging.getLogger("MainPipeline")

    solicitacao = approval_manager.obter_solicitacao(request_id)

    if solicitacao is None:
        raise ValueError("Solicitação de aprovação não encontrada.")

    if solicitacao.status != ApprovalStatus.APPROVED:
        raise PermissionError(
            "A solicitação não está aprovada e não pode ser executada."
        )

    equipamento = solicitacao.equipamento
    acao_id = solicitacao.acao_id

    driver_normalizado = tipo_driver.strip().lower()

    if driver_normalizado == "netmiko":
        segredo_resolvido = (
            secret_name or os.getenv("ROUTER_SECRET_NAME")
        )

        driver = NetworkDriverFactory.criar_driver(
            tipo_driver,
            nome_equipamento=equipamento,
            ip=ip_equipamento,
            device_type=device_type,
            secret_name=segredo_resolvido,
            aws_manager=aws_manager,
        )
    else:
        driver = NetworkDriverFactory.criar_driver(
            tipo_driver,
            nome_equipamento=equipamento,
        )

    sucesso = executar_acao_aprovada(
        approval_manager=approval_manager,
        driver=driver,
        request_id=request_id,
        equipamento=equipamento,
        acao_id=acao_id,
    )

    logger.info(
        "Execução de solicitação aprovada finalizada | "
        "Solicitação=%s | Equipamento=%s | Ação=%s | Sucesso=%s",
        request_id,
        equipamento,
        acao_id,
        sucesso,
    )

    return sucesso


def _processar_evento_gatilho(
    evento: Dict[str, Any],
    tipo_driver: str = "simulador",
    ip_equipamento: Optional[str] = None,
    device_type: str = "cisco_ios",
    secret_name: Optional[str] = None,
    aws_manager: Optional[AWSManager] = None,
    config: Optional[AppConfig] = None,
    approval_manager: Optional[ApprovalManager] = None,
) -> IncidenteRede:

    return executar_pipeline(
        tipo_driver=tipo_driver,
        log_bruto_externo=evento.get("log_bruto"),
        equipamento_externo=evento.get("equipamento"),
        ip_equipamento=evento.get("ip") or ip_equipamento,
        device_type=evento.get("device_type") or device_type,
        secret_name=evento.get("secret_name") or secret_name,
        aws_manager=aws_manager,
        config=config,
        approval_manager=approval_manager,
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Net-AI Remediator Pipeline"
    )

    parser.add_argument(
        "--driver",
        default="simulador",
        help="Tipo de driver de rede (padrão: simulador)",
    )

    parser.add_argument(
        "--ip",
        default=os.getenv("ROUTER_IP"),
        help="Endereço IP de gerência do equipamento",
    )

    parser.add_argument(
        "--device-type",
        default=os.getenv("ROUTER_DEVICE_TYPE", "cisco_ios"),
        help="Tipo de dispositivo Netmiko",
    )

    parser.add_argument(
        "--secret-name",
        default=os.getenv("ROUTER_SECRET_NAME"),
        help="Nome do segredo no AWS Secrets Manager",
    )

    parser.add_argument(
        "--webhook",
        action="store_true",
        help="Inicia servidor HTTP Webhook",
    )

    parser.add_argument(
        "--syslog",
        action="store_true",
        help="Inicia listener UDP Syslog",
    )

    parser.add_argument(
        "--webhook-port",
        type=int,
        default=int(os.getenv("WEBHOOK_PORT", "8080")),
        help="Porta do servidor Webhook HTTP",
    )

    parser.add_argument(
        "--syslog-port",
        type=int,
        default=int(os.getenv("SYSLOG_PORT", "1514")),
        help="Porta do listener UDP Syslog",
    )

    return parser.parse_args()


if __name__ == "__main__":
    configurar_logging()

    args = _parse_args()
    config = AppConfig()
    aws_compartilhado = _preparar_aws_manager(config)

    # Uma instância compartilhada mantém as solicitações
    # disponíveis entre eventos durante a execução do processo.
    approval_manager_compartilhado = ApprovalManager()

    if args.webhook:
        servidor_http = WebhookEventServer(
            port=args.webhook_port,
            callback_evento=lambda ev: _processar_evento_gatilho(
                ev,
                tipo_driver=args.driver,
                ip_equipamento=args.ip,
                device_type=args.device_type,
                secret_name=args.secret_name,
                aws_manager=aws_compartilhado,
                config=config,
                approval_manager=approval_manager_compartilhado,
            ),
        )

        servidor_http.iniciar(bloqueante=True)

    elif args.syslog:
        servidor_syslog = SyslogUDPServer(
            port=args.syslog_port,
            callback_evento=lambda ev: _processar_evento_gatilho(
                ev,
                tipo_driver=args.driver,
                ip_equipamento=args.ip,
                device_type=args.device_type,
                secret_name=args.secret_name,
                aws_manager=aws_compartilhado,
                config=config,
                approval_manager=approval_manager_compartilhado,
            ),
        )

        servidor_syslog.iniciar(bloqueante=True)

    else:
        incidente_final = executar_pipeline(
            tipo_driver=args.driver,
            ip_equipamento=args.ip,
            device_type=args.device_type,
            secret_name=args.secret_name,
            aws_manager=aws_compartilhado,
            config=config,
            approval_manager=approval_manager_compartilhado,
        )

        print(f"\nResumo final: {incidente_final}")
