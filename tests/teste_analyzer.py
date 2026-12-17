
import json
from unittest.mock import Mock, patch

from src.ai.analyzer import NetworkAIAnalyzer


def criar_resposta_ollama(dados):
    response = Mock()
    response.status_code = 200
    response.json.return_value = {
        "response": json.dumps(dados)
    }
    return response


def test_analyzer_retorna_acao_valida():
    dados = {
        "diagnostico": "Falha identificada na interface.",
        "severidade": "ALTA",
        "acao_id": "show_interfaces",
    }

    with patch(
        "src.ai.analyzer.requests.post",
        return_value=criar_resposta_ollama(dados),
    ):
        analyzer = NetworkAIAnalyzer()

        resultado = analyzer.analisar_log_rede(
            "Interface caiu",
            "router-borda-sp01",
        )

    assert resultado["acao_id"] == "show_interfaces"
    assert resultado["severidade"] == "ALTA"


def test_analyzer_bloqueia_acao_desconhecida():
    dados = {
        "diagnostico": "Problema identificado.",
        "severidade": "MEDIA",
        "acao_id": "format_router",
    }

    with patch(
        "src.ai.analyzer.requests.post",
        return_value=criar_resposta_ollama(dados),
    ):
        analyzer = NetworkAIAnalyzer()
        resultado = analyzer.analisar_log_rede(
            "Erro de rede",
            "router-borda-sp01",
        )

    assert resultado["acao_id"] is None


def test_analyzer_aceita_acao_nula():
    dados = {
        "diagnostico": "Não foi identificada ação necessária.",
        "severidade": "BAIXA",
        "acao_id": None,
    }

    with patch(
        "src.ai.analyzer.requests.post",
        return_value=criar_resposta_ollama(dados),
    ):
        analyzer = NetworkAIAnalyzer()
        resultado = analyzer.analisar_log_rede(
            "Log informativo",
            "router-borda-sp01",
        )

    assert resultado["acao_id"] is None


def test_analyzer_corrige_severidade_invalida():
    dados = {
        "diagnostico": "Problema identificado.",
        "severidade": "URGENTE",
        "acao_id": "show_logging",
    }

    with patch(
        "src.ai.analyzer.requests.post",
        return_value=criar_resposta_ollama(dados),
    ):
        analyzer = NetworkAIAnalyzer()
        resultado = analyzer.analisar_log_rede(
            "Erro no equipamento",
            "router-borda-sp01",
        )

    assert resultado["severidade"] == "MEDIA"


def test_analyzer_fallback_quando_ollama_indisponivel():
    with patch(
        "src.ai.analyzer.requests.post",
        side_effect=ConnectionError("Ollama indisponível"),
    ):
        analyzer = NetworkAIAnalyzer()
        resultado = analyzer.analisar_log_rede(
            "Falha de conexão",
            "router-borda-sp01",
        )

    assert resultado["acao_id"] is None
    assert resultado["severidade"] == "MEDIA"


def test_analyzer_rejeita_json_invalido():
    response = Mock()
    response.status_code = 200
    response.json.return_value = {
        "response": "isso não é um JSON válido"
    }

    with patch(
        "src.ai.analyzer.requests.post",
        return_value=response,
    ):
        analyzer = NetworkAIAnalyzer()
        resultado = analyzer.analisar_log_rede(
            "Falha de rede",
            "router-borda-sp01",
        )

    assert resultado["acao_id"] is None
