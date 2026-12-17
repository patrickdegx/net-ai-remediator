
from dataclasses import dataclass
from typing import Optional


@dataclass
class DiagnosticoIA:
    diagnostico: str
    severidade: str
    acao_id: Optional[str]


@dataclass
class IncidenteRede:
    incidente_id: str
    equipamento: str
    severidade: str
    diagnostico: str
    acao_id: Optional[str]
    s3_key: Optional[str] = None
    status: str = "PENDENTE"
    approval_request_id: Optional[str] = None
    
