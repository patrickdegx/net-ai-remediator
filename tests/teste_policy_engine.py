
from src.security.policy_engine import avaliar_acao, obter_comando, Decision


def test_acao_segura():
    assert avaliar_acao(
        "router-borda-sp01", "show_logging"
    ) == Decision.AUTO_APPROVE


def test_acao_exige_aprovacao():
    assert avaliar_acao(
        "router-borda-sp01", "clear_counters"
    ) == Decision.REQUIRE_APPROVAL


def test_acao_desconhecida_bloqueada():
    assert avaliar_acao(
        "router-borda-sp01", "comando_desconhecido"
    ) == Decision.BLOCK


def test_equipamento_desconhecido_bloqueado():
    assert avaliar_acao(
        "roteador-desconhecido", "show_logging"
    ) == Decision.BLOCK


def test_acao_retorna_comando_fixo():
    assert obter_comando("show_logging") == "show logging"


def test_acao_desconhecida_nao_retorna_comando():
    assert obter_comando("comando_inventado") is None
