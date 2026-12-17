
from src.security.policy_engine import avaliar_acao, Decision


def test_acao_segura():
    assert avaliar_acao(
        "router-lab-cisco", "show_version"
    ) == Decision.AUTO_APPROVE


def test_acao_exige_aprovacao():
    assert avaliar_acao(
        "router-lab-cisco", "clear_counters"
    ) == Decision.REQUIRE_APPROVAL


def test_acao_desconhecida_bloqueada():
    assert avaliar_acao(
        "router-lab-cisco", "comando_desconhecido"
    ) == Decision.BLOCK


def test_equipamento_desconhecido_bloqueado():
    assert avaliar_acao(
        "roteador-desconhecido", "show_version"
    ) == Decision.BLOCK
