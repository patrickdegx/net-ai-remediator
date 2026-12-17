# Net AI Remediator

**Automação inteligente de monitoramento, diagnóstico e remediação de redes utilizando Python, Inteligência Artificial e serviços AWS.**

O Net AI Remediator é um projeto de automação de infraestrutura de redes desenvolvido em Python. Seu objetivo é coletar eventos de equipamentos de rede, analisar logs, identificar possíveis problemas e executar ações de diagnóstico ou remediação de acordo com políticas de segurança previamente definidas.

A aplicação utiliza um modelo de linguagem local, executado pelo Ollama, para interpretar eventos de rede e sugerir ações. A execução, entretanto, não fica sob controle livre da IA: as ações são validadas por um mecanismo determinístico de políticas, com suporte à aprovação humana, auditoria e bloqueio de operações não autorizadas.

O projeto foi desenvolvido para operar inicialmente em ambiente de laboratório, utilizando um simulador de roteador e serviços AWS locais por meio do LocalStack.

---

## 1. Objetivos do projeto

- Automatizar a coleta e o processamento de eventos de rede.
- Interpretar logs de equipamentos utilizando Inteligência Artificial.
- Identificar possíveis falhas e gerar diagnósticos compreensíveis.
- Estruturar dados de saída de equipamentos de rede.
- Aplicar políticas de segurança antes da execução de comandos.
- Executar automaticamente ações previamente autorizadas.
- Solicitar aprovação humana para ações que exigem autorização.
- Bloquear ações desconhecidas ou não autorizadas.
- Registrar decisões, aprovações e resultados em logs de auditoria.
- Armazenar informações de incidentes e relatórios em serviços AWS.

## 2. Arquitetura e fluxo de funcionamento

O processamento é organizado em etapas:

1. **Recebimento do evento:** a aplicação recebe informações por meio de Syslog, Webhook ou execução direta pelo terminal.
2. **Coleta de informações:** o driver de rede coleta logs e informações do equipamento.
3. **Estruturação dos dados:** o TextFSM permite transformar determinadas saídas de CLI em dados estruturados.
4. **Análise inteligente:** o Ollama processa os logs e o contexto histórico disponível, retornando um diagnóstico, uma severidade e um identificador de ação.
5. **Avaliação de políticas:** o Policy Engine verifica se a ação está autorizada para aquele equipamento.
6. **Decisão de execução:** a aplicação executa ações previamente autorizadas, solicita aprovação humana quando necessário ou bloqueia ações não permitidas.
7. **Execução controlada:** o driver executa somente comandos definidos no catálogo autorizado.
8. **Auditoria:** as decisões e os resultados são registrados.
9. **Persistência e notificação:** quando a integração AWS está disponível, os dados são armazenados e os alertas são encaminhados pelos serviços configurados.

### Fluxo simplificado

```text
       Evento de rede
              |
              v
      Syslog / Webhook
              |
              v
       Driver de rede
              |
              v
       Coleta de logs
              |
              v
      Parser / TextFSM
              |
              v
        Ollama (IA)
              |
              v
       Diagnóstico + ação
              |
              v
        Policy Engine
              |
       +------+------+
       |      |      |
       v      v      v
     AUTO   APROVAR  BLOQUEAR
       |      |      |
       v      v      v
    Executar  Aprovação  Registrar
       |      humana     bloqueio
       v        |
       +--------+
            |
            v
       Auditoria
            |
            v
     Persistência AWS
```

## 3. Tecnologias e ferramentas

| Tecnologia | Aplicação no projeto |
|---|---|
| Python | Linguagem principal e implementação da automação. |
| Ollama | Execução local do modelo de IA para análise de logs. |
| Netmiko | Comunicação SSH com equipamentos de rede. |
| TextFSM | Parsing e estruturação de saídas de CLI. |
| AWS LocalStack | Simulação local de serviços AWS. |
| Amazon S3 | Armazenamento de relatórios de incidentes. |
| Amazon DynamoDB | Persistência de informações e histórico de incidentes. |
| Amazon SQS | Encaminhamento de mensagens e alertas. |
| Amazon SNS | Notificações de incidentes críticos. |
| AWS Secrets Manager | Integração para recuperação de credenciais de equipamentos. |
| Pytest | Testes automatizados. |
| Docker / Docker Compose | Organização e execução do ambiente de serviços locais. |
| Syslog / Webhook | Recebimento de eventos externos. |
| Logging | Registro de eventos e execução da aplicação. |

## 4. Estrutura do projeto

```text
net-ai-remediator/
│
├── main.py
├── requirements.txt
├── pytest.ini
├── dockerfile
├── README.md
│
├── infra/
│   └── docker-compose.yml
│
├── docs/
│   └── CONTEXT.md
│
├── src/
│   ├── ai/
│   │   └── analyzer.py
│   │
│   ├── cloud/
│   │   └── aws_client.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   └── models.py
│   │
│   ├── network/
│   │   ├── drivers.py
│   │   ├── parser.py
│   │   └── templates/
│   │
│   ├── security/
│   │   ├── policy_engine.py
│   │   ├── approval_manager.py
│   │   ├── approved_executor.py
│   │   └── audit_logger.py
│   │
│   └── triggers/
│       └── event_trigger.py
│
└── tests/
    ├── teste_analyzer.py
    ├── teste_approval_manager.py
    ├── teste_audit_logger.py
    ├── teste_concorrencia_aprovacao.py
    ├── teste_execucao_aprovada.py
    ├── teste_pipeline_aprovacao.py
    ├── teste_policy_engine.py
    ├── teste_protecao_executor.py
    └── teste_revalidacao_politica.py
```

## 5. Mecanismos de segurança e controle

Um dos principais objetivos do projeto é impedir que a Inteligência Artificial execute comandos arbitrários diretamente nos equipamentos.

Para isso, a aplicação utiliza um catálogo fechado de ações e um mecanismo de políticas.

### Policy Engine

Cada ação recebe uma decisão:

| Decisão | Comportamento |
|---|---|
| AUTO_APPROVE | Ação previamente autorizada, executada automaticamente. |
| REQUIRE_APPROVAL | Exige aprovação humana antes da execução. |
| BLOCK | Ação não autorizada ou desconhecida, bloqueada. |

O equipamento também precisa possuir uma política cadastrada. Ações não reconhecidas ou sem autorização explícita são bloqueadas.

### Aprovação humana

O Approval Manager controla o ciclo de vida das solicitações de aprovação.

Uma ação que exige autorização permanece pendente até que um responsável aprove ou rejeite a solicitação.

O Approved Executor verifica a aprovação e revalida as condições de segurança antes de permitir a execução.

### Auditoria

O Audit Logger registra eventos relevantes, incluindo:

- Solicitações de aprovação.
- Aprovações e rejeições.
- Bloqueios de políticas.
- Tentativas de execução.
- Execuções bem-sucedidas.
- Falhas durante a execução.

Esses registros permitem acompanhar o histórico das decisões tomadas pela automação.

## 6. Drivers de rede

O projeto utiliza uma arquitetura de drivers para separar a lógica de automação da comunicação com os equipamentos.

Atualmente, existem duas modalidades principais:

**Simulador de roteador**

Permite executar e testar o fluxo de automação sem depender de equipamentos físicos.

**Driver Netmiko**

Permite estabelecer comunicação SSH com equipamentos compatíveis, coletar informações e executar comandos autorizados.

A compatibilidade efetiva de comandos depende do fabricante, sistema operacional e configuração de cada equipamento. Os comandos e políticas devem ser validados individualmente antes de qualquer utilização em equipamentos reais.

## 7. Integração com Inteligência Artificial

O módulo `analyzer.py` utiliza o Ollama para processar logs e produzir diagnósticos em linguagem natural.

A análise considera informações como:

- Mensagens de Syslog.
- Eventos de interfaces.
- Problemas de conectividade.
- Eventos relacionados a protocolos de roteamento.
- Histórico recente de incidentes, quando disponível.

A IA retorna informações estruturadas, incluindo diagnóstico, severidade e identificador de ação.

A IA não define livremente os comandos executados. A decisão final depende do catálogo de ações e do Policy Engine.

## 8. Integração com AWS e LocalStack

O projeto utiliza o LocalStack para simular serviços AWS durante o desenvolvimento e os testes.

| Serviço | Finalidade |
|---|---|
| S3 | Armazenamento de relatórios de incidentes em JSON. |
| DynamoDB | Registro e consulta do histórico de incidentes. |
| SQS | Encaminhamento de mensagens relacionadas aos eventos. |
| SNS | Envio de notificações para incidentes críticos. |
| Secrets Manager | Recuperação de credenciais de acesso aos equipamentos. |

Essa arquitetura permite desenvolver e testar integrações com serviços de nuvem sem depender inicialmente de uma conta AWS com recursos reais.

## 9. Requisitos

Antes de executar o projeto, tenha instalado:

- Python 3.12 ou superior compatível com as dependências utilizadas.
- Git.
- Ollama.
- Docker e Docker Compose, caso utilize o ambiente LocalStack.
- Um modelo de linguagem instalado no Ollama.

A comunicação com equipamentos reais também exige conectividade SSH, credenciais adequadas e configuração correta do driver.

## 10. Instalação

Clone o repositório:

```powershell
git clone https://github.com/patrickdegx/net-ai-remediator.git
```

Entre na pasta:

```powershell
cd net-ai-remediator
```

Crie um ambiente virtual:

```powershell
python -m venv .venv
```

Ative o ambiente virtual:

```powershell
.\.venv\Scripts\Activate.ps1
```

Atualize o pip:

```powershell
python -m pip install --upgrade pip
```

Instale as dependências:

```powershell
pip install -r requirements.txt
```

## 11. Configuração do Ollama

Instale e inicie o Ollama.

Baixe um modelo compatível, por exemplo:

```powershell
ollama pull llama3.2
```

Inicie o serviço do Ollama e configure o modelo e o endereço de conexão conforme as opções disponíveis no projeto.

## 12. Executando a automação

### Execução pelo terminal

O modo padrão utiliza o driver simulador:

```powershell
python main.py
```

Esse modo permite executar o pipeline principal sem conectar a um roteador físico.

### Recebimento por Webhook

```powershell
python main.py --webhook
```

O servidor recebe eventos HTTP e encaminha os dados para o pipeline de processamento.

### Recebimento por Syslog

```powershell
python main.py --syslog
```

O servidor recebe mensagens Syslog por UDP e encaminha os eventos para análise.

### Utilização de driver Netmiko

A execução com equipamentos reais depende de configuração de endereço IP, tipo de dispositivo, credenciais e rede de gerência.

Exemplo de parâmetros:

```powershell
python main.py --driver netmiko --ip 10.255.255.10 --device-type cisco_ios
```

As credenciais devem ser configuradas por meio dos mecanismos previstos no projeto. Não coloque senhas diretamente no código ou no repositório.

**Importante:** o uso de Netmiko deve ser validado em laboratório antes de qualquer execução em infraestrutura real. O catálogo de ações e as políticas precisam corresponder aos comandos suportados pelo equipamento.

## 13. Executando os testes

O projeto utiliza Pytest para validar seus componentes e regras de segurança.

Execute todos os testes:

```powershell
python -m pytest -v
```

Os testes contemplam:

- Análise de logs.
- Avaliação de políticas.
- Solicitações de aprovação.
- Aprovação e rejeição de ações.
- Proteção do executor.
- Revalidação de políticas.
- Auditoria.
- Concorrência no gerenciamento de aprovações.
- Integração do pipeline de remediação.

## 14. Estado atual do projeto

O projeto encontra-se em desenvolvimento, com o pipeline principal de automação implementado e mecanismos de controle de execução integrados.

**Funcionalidades implementadas:**

- Pipeline de processamento de eventos de rede.
- Simulador de roteador.
- Driver de comunicação SSH com Netmiko.
- Coleta de logs e informações de CLI.
- Parsing de saídas com TextFSM.
- Análise inteligente utilizando Ollama.
- Integração com serviços AWS via LocalStack.
- Recebimento de eventos por Syslog e Webhook.
- Catálogo fechado de ações.
- Motor de políticas de execução.
- Gerenciamento de aprovação humana.
- Executor de ações aprovadas.
- Registro de auditoria.
- Testes automatizados dos mecanismos implementados.

**Evoluções planejadas:**

- Aprimoramento das políticas por fabricante e equipamento.
- Expansão do catálogo de ações de diagnóstico e remediação.
- Persistência de solicitações de aprovação entre reinicializações.
- Melhorias na interação de aprovação pelo terminal.
- Desenvolvimento futuro de uma interface web para acompanhamento de incidentes e gerenciamento de aprovações.

A interface web é uma evolução planejada, não um requisito para a execução do pipeline atual.

## 15. Considerações finais

O Net AI Remediator explora a integração entre automação de redes, Inteligência Artificial, infraestrutura em nuvem e mecanismos de segurança.

A proposta é reduzir tarefas manuais de monitoramento e diagnóstico, permitindo que eventos de rede sejam processados automaticamente e que ações previamente autorizadas sejam executadas de maneira controlada.

O projeto também demonstra a aplicação de conceitos de engenharia de software, integração de sistemas, observabilidade, políticas de execução e testes automatizados em um cenário prático de infraestrutura de redes.

---

**Repositório:** https://github.com/patrickdegx/net-ai-remediator

**Linguagem principal:** Python

**Categoria:** Automação de redes | Infraestrutura | Inteligência Artificial | Cloud Computing