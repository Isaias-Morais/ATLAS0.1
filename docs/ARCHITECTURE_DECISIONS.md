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

- Routes (`/auth`, `/users`, `/reminders`, `/commands`, `/conversations`, `/memories`).
- Services (incluindo `AIService`, `ConversationService` e `MemoryService`).
- Repositories (usuários, lembretes, conversas e memórias).
- Models (`User`, `Reminder`, `Conversation`, `ConversationMessage`, `UserMemory`).
- Schemas.
- Security (`auth`, `jwt`, `password`, `privacy`).
- Interpreter.
- CommandValidator e Dispatcher.
- AIRouter, PromptBuilder e AI Providers.

### Fluxo de comandos identificado

Frontend → API (`/commands/`) → Interpreter → (fallback: AIService com histórico recente + memórias relevantes + contexto temporal) → CommandValidator → Dispatcher → Services → Persistência ou integração externa.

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

### ADR-012: Continuidade de conversa, memória básica e privacidade (Fase 4 — ATLAS0.1)
Estado: APROVADA E IMPLEMENTADA NO ATLAS0.1 (04/12/2026).

Preservando `ADR-001` e `ADR-002` (sem antecipar `Orchestrator`, `Planner` ou `pgvector` do `ATLAS` futuro), o `ATLAS0.1` adota:
- **Continuidade de conversa por `conversation_id`:** sessões identificadas por UUID nas tabelas `conversations` e `conversation_messages`, mantendo `awaiting_clarification` e enviando ao `AIService` apenas o histórico recente da própria conversa limitado por `CONVERSATION_HISTORY_LIMIT` (`12`) e `CONVERSATION_HISTORY_MAX_CHARS` (`4000`).
- **Memória básica estruturada:** persistência relacional em `user_memories` (`UserMemory`) com extração determinística simples, `memory_key`, `expires_at` e recuperação por relevância lexical + recência limitada a `MEMORY_MAX_ITEMS_IN_PROMPT` (`5`). A busca semântica vetorial via `pgvector` (`ADR-008`) permanece como evolução futura do `ATLAS`.
- **Controles de privacidade:** ownership estrito por `user_id` (`403`/`404`), filtro anti-segredos e sanitização em `backend/app/security/privacy.py` (`contains_sensitive_secret` / `sanitize_for_history`), modo privado (`private_mode` / `save_memory=False`, que não persiste turnos nem injeta memórias) e rotas explícitas de consulta e exclusão pelo usuário (`/conversations` e `/memories`).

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

- Estratégia definitiva de memória semântica de longo prazo (`pgvector`, sumarização e retenção avançada).
- Contrato entre Orchestrator e Interpreter.
- Modelo de execução de agentes.
- Seleção definitiva de frameworks.
- Estratégia de sincronização.
- Política de execução offline.
- Estratégia de filas e tarefas em segundo plano.
- Modelo de implantação.

Nenhuma tecnologia considerada deve ser tratada como obrigatória sem decisão posterior.