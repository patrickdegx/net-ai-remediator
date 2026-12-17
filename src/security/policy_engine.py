
from enum import Enum


class Decision(str, Enum):
    AUTO_APPROVE = "AUTO_APPROVE"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
    BLOCK = "BLOCK"


# Catálogo fechado de ações e seus respectivos comandos.
# A IA não pode definir ou modificar esses comandos.
ACOES = {
    "show_logging": "show logging",
    "show_interfaces": "show interfaces",
    "clear_counters": "clear counters",
}


# Políticas específicas por equipamento.
# Ações não cadastradas são bloqueadas por padrão.
POLICIES = {
    "router-borda-sp01": {
        "show_logging": Decision.AUTO_APPROVE,
        "show_interfaces": Decision.AUTO_APPROVE,
        "clear_counters": Decision.REQUIRE_APPROVAL,
    }
}


def avaliar_acao(equipamento: str, acao: str) -> Decision:
    # Não permite ações que não existem no catálogo.
    if acao not in ACOES:
        return Decision.BLOCK

    politica = POLICIES.get(equipamento)

    # Equipamento sem política cadastrada: bloqueia.
    if politica is None:
        return Decision.BLOCK

    # Ação sem autorização explícita: bloqueia.
    return politica.get(acao, Decision.BLOCK)


def obter_comando(acao: str) -> str | None:
    """Retorna somente comandos cadastrados no catálogo."""
    return ACOES.get(acao)
