# Biblioteca padrão do Python para ler variáveis de ambiente do sistema operacional
# ou do container (ex.: LOCALSTACK_HOST, AWS_REGION, AWS_DEFAULT_REGION, OLLAMA_URL).
import os

# Decorador da biblioteca padrão do Python (adicionado no Python 3.7) que gera
# automaticamente métodos úteis em classes focadas em guardar dados (como __init__,
# __repr__ e __eq__), evitando código repetitivo.
from dataclasses import dataclass



# URL padrão do endpoint de geração do Ollama quando nenhuma URL é informada.
DEFAULT_OLLAMA_URL = "http://localhost:11434/api/generate"

# Função única para centralizar a regra de normalizar a url do modelo Ollama 

def normalizar_ollama_url(url: str | None) -> str:
    url_limpa = (url or DEFAULT_OLLAMA_URL).strip().rstrip("/")
    if not url_limpa.endswith("/api/generate"):
        url_limpa = f"{url_limpa}/api/generate"
    return url_limpa


# Função auxiliar para resolver a região AWS sem conflito entre AWS_REGION e
# AWS_DEFAULT_REGION (usando "us-east-1" como fallback seguro).
def _resolver_regiao_aws() -> str:
    regiao = (os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1").strip()
    return regiao or "us-east-1"


# @dataclass(frozen=True) transforma AppConfig em uma classe de dados "imutável":
# depois de criada, tentar alterar um atributo (ex.: cfg.s3_bucket = "outro") gera erro.
# Isso ajuda a evitar que alguma parte do código mude configuração sem querer em execução.
@dataclass(frozen=True)
class AppConfig:
    # os.getenv("NOME_VARIAVEL", "valor_padrao"):
    # Se existir a variável de ambiente (por exemplo, dentro do Docker Compose), usa ela;
    # se não existir, cai no valor padrão seguro ("localhost").
    localstack_host: str = os.getenv("LOCALSTACK_HOST", "localhost")
    # Resolve a região checando primeiro AWS_REGION, depois AWS_DEFAULT_REGION e por fim "us-east-1".
    aws_region: str = _resolver_regiao_aws()

    # Nomes padrão dos recursos usados no projeto (LocalStack / AWS), permitindo
    # sobrescrita via variáveis de ambiente caso sejam definidas no .env ou container.
    # O ": str" após o nome é um "type hint" (dica de tipo) para legibilidade e editores.
    s3_bucket: str = os.getenv("AWS_S3_BUCKET", "net-ai-remediator-relatorios")
    dynamodb_table: str = os.getenv("AWS_DYNAMODB_TABLE", "net-ai-incidentes")
    sqs_queue_name: str = os.getenv("AWS_SQS_QUEUE_NAME", "net-ai-alertas-queue")
    sns_topic_name: str = os.getenv("AWS_SNS_TOPIC_NAME", "net-ai-alertas-criticos")

    # Configurações do modelo local de IA via Ollama.
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3")
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")

    def __post_init__(self) -> None:
        # Como a dataclass tem frozen=True, o Python bloqueia fazer `self.ollama_url = ...`
        # depois que o objeto é criado. Por isso usamos `object.__setattr__`.
        # Aqui chamamos a função `normalizar_ollama_url` para limpar a URL e garantir
        # que ela termine em `/api/generate` sem duplicar se já tiver.
        object.__setattr__(self, "ollama_url", normalizar_ollama_url(self.ollama_url))

    # @property faz um método se comportar como um atributo somente leitura:
    # você acessa `config.localstack_endpoint` (sem parênteses), e ele monta a URL
    # dinamicamente com base no `localstack_host` atual.
    @property
    def localstack_endpoint(self) -> str:
        # f-string: permite inserir variáveis direto dentro da string usando {chaves}.
        return f"http://{self.localstack_host}:4566"