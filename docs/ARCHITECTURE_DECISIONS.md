# ATLAS - Architecture Decisions

## 1. Estratégia arquitetural

O projeto possui duas referências:

- ATLAS0.1: implementação atual.
- ATLAS Target Architecture: arquitetura futura desejada.

A arquitetura atual será preservada enquanto a arquitetura de destino será projetada separadamente.

A migração entre ambas deverá ocorrer progressivamente, mediante decisões e autorizações explícitas.

## 2. Arquitetura atual: ATLAS0.1

### Tecnologias identificadas

| Camada | Tecnologia |
|---|---|
| Backend | Python / FastAPI |
| Validação | Pydantic |
| Persistência | SQLAlchemy |
| Banco documentado | PostgreSQL |
| Autenticação | JWT |
| IA | Gemini / FakeAI |
| Frontend | HTML / CSS / JavaScript |
| Voz | Web Speech API |

### Componentes identificados

- Routes.
- Services.
- Repositories.
- Models.
- Schemas.
- Interpreter.
- Dispatcher.
- AIService.
- AIRouter.
- AI Providers.

### Fluxo de comandos identificado

Frontend → API → Interpreter → Dispatcher → Services → Persistência ou integração externa.

A participação da camada de IA nesse fluxo ainda precisa ser confirmada.

## 3. Arquitetura futura: ATLAS Target Architecture

A arquitetura de destino deverá considerar os seguintes componentes:

### 3.1 Interfaces

Responsáveis pela comunicação com o usuário.

- PWA.
- Tablet.
- Mobile.
- Desktop.
- WhatsApp.
- Voz.
- Android Auto.

### 3.2 API Gateway

Responsável por receber requisições das interfaces, validar autenticação, aplicar políticas de acesso e encaminhar solicitações ao núcleo central.

### 3.3 Atlas Orchestrator

Núcleo coordenador do sistema.

Responsabilidades previstas:
- Receber solicitações.
- Gerenciar contexto.
- Coordenar interpretação.
- Decidir entre execução direta e planejamento.
- Encaminhar tarefas.
- Controlar execução.
- Aplicar políticas de autorização.

### 3.4 Interpreter

Responsável por converter solicitações em estruturas compreensíveis pelo sistema.

Deverá aproveitar comandos determinísticos quando apropriado e utilizar IA quando necessário.

### 3.5 Planner

Responsável por decompor tarefas complexas em etapas executáveis.

### 3.6 Dispatcher e Execution Manager

Responsáveis pelo encaminhamento e execução controlada de tarefas.

### 3.7 Memory Manager

Responsável pela memória de trabalho e memória de longo prazo.

### 3.8 AI Provider Router

Responsável por selecionar provedores conforme:
- Tipo de tarefa.
- Disponibilidade.
- Custo.
- Latência.
- Capacidade.
- Conectividade.

Provedores considerados:
- OpenAI.
- Gemini.
- Ollama e modelos locais.

### 3.9 Tool Manager e Integrations

Camada responsável pela comunicação com ferramentas e serviços externos.

Integrações consideradas:
- Calendário.
- E-mail.
- Música.
- Lembretes.
- WhatsApp.
- Automações.

### 3.10 Persistência

PostgreSQL como base de persistência principal considerada.

pgvector como opção para recuperação semântica e memória vetorial.

## 4. Diagrama conceitual de destino

```text
             INTERFACES
  Web | Mobile | Desktop | WhatsApp
          Tablet | Android Auto
                  |
                  v
              API Gateway
                  |
                  v
          ATLAS ORCHESTRATOR
                  |
       +----------+----------+
       |          |          |
       v          v          v
   Interpreter  Planner   Context
       |          |          |
       +----------+----------+
                  |
                  v
          Execution Manager
                  |
        +---------+---------+
        |         |         |
        v         v         v
     Services  AI Router  Tool Manager
        |         |         |
        v         v         v
     Database  Providers  Integrations
        |
        v
   PostgreSQL
   PostgreSQL + pgvector
```

Diagrama conceitual. Não representa a implementação atual.

## 5. Decisões e diretrizes registradas

### ADR-001: Preservar a implementação atual
Estado: APROVADA.

A implementação ATLAS0.1 não será descartada por causa da arquitetura futura.

### ADR-002: Separar arquitetura atual e futura
Estado: APROVADA.

A arquitetura de destino será documentada separadamente.

### ADR-003: Autonomia equilibrada
Estado: DIRETRIZ ACEITA.

Ações terão diferentes níveis de autorização conforme o risco.

### ADR-004: Memória de curto e longo prazo
Estado: DIRETRIZ ACEITA.

A solução deverá contemplar os dois níveis de memória.

### ADR-005: Múltiplos provedores de IA
Estado: DIRETRIZ ACEITA.

A arquitetura deverá suportar provedores diferentes.

### ADR-006: Hospedagem em nuvem
Estado: DIRETRIZ ACEITA.

A direção de infraestrutura contempla hospedagem em nuvem.

### ADR-007: Pydantic AI
Estado: TECNOLOGIA CONSIDERADA.

Sua adoção definitiva ainda precisa ser validada.

### ADR-008: PostgreSQL e pgvector
Estado: DIRETRIZ DE PROJETO.

PostgreSQL é a base considerada; pgvector é uma opção planejada para memória semântica.

### ADR-009: Docker
Estado: TECNOLOGIA CONSIDERADA.

A adoção deverá ser avaliada na evolução da infraestrutura.

### ADR-010: WebSocket
Estado: TECNOLOGIA CONSIDERADA.

Pode atender comunicação em tempo real entre interfaces e backend.

### ADR-011: LangGraph
Estado: POSSIBILIDADE FUTURA.

Considerado para workflows duráveis, checkpoints e aprovações.

## 6. Segurança e execução

A arquitetura futura deverá possuir:
- Autenticação.
- Autorização.
- Registro de execução.
- Controle de permissões.
- Confirmação para ações de alto risco.
- Comunicação HTTPS.
- Proteção de informações sensíveis.

## 7. Decisões ainda pendentes

- Estratégia definitiva de memória.
- Contrato entre Orchestrator e Interpreter.
- Modelo de execução de agentes.
- Seleção definitiva de frameworks.
- Estratégia de sincronização.
- Política de execução offline.
- Estratégia de filas e tarefas em segundo plano.
- Modelo de implantação.

Nenhuma tecnologia considerada deve ser tratada como obrigatória sem decisão posterior.