# Net-AI Remediator

Ferramenta em Python de monitoramento, diagnóstico e remediação de incidentes de rede e nuvem, combinando drivers de rede, *parsing* com TextFSM, análise com IA local via Ollama e serviços AWS simulados via LocalStack.

**Última atualização:** 24/11/2026

## Arquitetura e Módulos
- **Camada de Rede (`src/network/`):** `NetworkDriverInterface`, `SimuladorRoteadorDriver`, `NetmikoRouterDriver` (com *retry/backoff* e tratamento de erros), `NetworkDriverFactory`, `NetworkParser` e *templates* em `src/network/templates/`[cite: 4, 5].
- **Camada de IA (`src/ai/`):** `NetworkAIAnalyzer` integrado ao Ollama (`llama3`, `temperature: 0.0`), com suporte a histórico recente (RAG) do DynamoDB, validação de comandos seguros e *fallback*[cite: 2, 5].
- **Camada Cloud (`src/cloud/`):** `AWSManager` operando com LocalStack (`S3`, `DynamoDB`, `Secrets Manager`, `SQS` e `SNS`), incluindo consulta de histórico de incidentes por equipamento (`buscar_historico_equipamento`)[cite: 4, 5].
- **Core (`src/core/`):** `AppConfig` em `config.py` e modelos `IncidenteRede` e `DiagnosticoIA` em `models.py`[cite: 1, 3, 5].
- **Orquestração (`main.py`):** Coordena coleta/simulação, coleta estruturada de CLI via TextFSM, consulta de histórico no DynamoDB, análise via IA, persistência/alertas/filas na camada cloud, remediação e sincronização de estado para `REMEDIADO` no DynamoDB.

## Como Executar

1. **Suba a infraestrutura local (LocalStack / Docker):**
   ```bash
   docker compose -f infra/docker-compose.yml up -d


Instale as dependências:

pip install -r requirements.txt

Configure as variáveis de ambiente (opcional):
Você pode definir variáveis via ambiente ou arquivo .env local (ignorado pelo Git)[cite: 5]:LOCALSTACK_HOST e AWS_DEFAULT_REGION (ex.: localhost e us-east-1)   OLLAMA_MODEL e OLLAMA_URL (normalizada automaticamente para incluir /api/generate)   ROUTER_SECRET_NAME (nome do segredo no AWS Secrets Manager ao usar --driver netmiko)   WEBHOOK_PORT e SYSLOG_PORT (padrões: 8080 e 1514)   

Execute a aplicação ou os testes:

Bash
# Execução padrão (driver simulador)
python main.py

# Execução com driver Netmiko e segredo via Secrets Manager
python main.py --driver netmiko --ip 10.255.255.10 --device-type cisco_ios --secret-name meu-segredo-router

# Modos de escuta em tempo real (Webhook / Syslog)
python main.py --webhook --webhook-port 8080
python main.py --syslog --syslog-port 1514


