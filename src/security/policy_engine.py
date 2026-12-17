
from enum import Enum


class Decision(str, Enum):
    AUTO_APPROVE = "AUTO_APPROVE"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
    BLOCK = "BLOCK"


# Política inicial: negar por padrão.
# As permissões são específicas por equipamento.
POLICIES = {
    "router-lab-cisco": {
        "show_version": Decision.AUTO_APPROVE,
        "show_interfaces": Decision.AUTO_APPROVE,
        "clear_counters": Decision.REQUIRE_APPROVAL,
    },
    "router-lab-mikrotik": {
        "show_interfaces": Decision.AUTO_APPROVE,
    },
    "router-lab-huawei": {
        "show_interfaces": Decision.AUTO_APPROVE,
    },
}


def avaliar_acao(equipamento: str, acao: str) -> Decision:
    equipamento_policy = POLICIES.get(equipamento)

    if equipamento_policy is None:
        return Decision.BLOCK

    return equipamento_policy.get(acao, Decision.BLOCK)
