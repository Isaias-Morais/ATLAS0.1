# Auditoria técnica completa — ATLAS

**Data da auditoria:** 29/11/2026  
**Última atualização incremental:** 03/12/2026  
**Escopo:** inspeção estática do repositório ATLAS0.1 e consolidação das evidências observadas. Não foram executados testes, migrações ou comandos de implementação na auditoria original de 29/11/2026 (a atualização de 03/12/2026 acrescenta reconciliação pós-commits, limpeza de histórico Git, correções de segurança em `/users` e JWT, e execução isolada da suíte segura). O conteúdo de `.env` e de arquivos de credenciais não foi consultado. Nenhuma conclusão confirma execução em ambiente ativo.

## 1. Resumo geral do estado atual

O ATLAS é um projeto em desenvolvimento composto por uma API FastAPI e uma interface web estática em HTML, CSS e JavaScript. O backend contém funcionalidades iniciais de autenticação, usuários, lembretes e comandos de música. Sua organização separa parte das responsabilidades em rotas, serviços, repositórios, modelos e schemas.

O fluxo de comandos observado usa um interpretador determinístico baseado em regras. Existe também uma estrutura inicial de IA com uma interface comum de provedor, implementação para Gemini, provedor falso, seletor, serviço e parser de resposta estruturada. Não foi confirmada a integração desse subsistema ao fluxo principal da API.

A persistência usa SQLAlchemy e uma URL de banco lida do ambiente. A aplicação cria tabelas no startup; não foram identificadas migrações. O frontend oferece login, envio de comandos, reconhecimento e síntese de voz pelo navegador e integração com o player do YouTube, mas há sinais de integração incompleta.

A visão de `AGENT.md` — memória, operação em segundo plano, sincronização e múltiplos dispositivos — é majoritariamente proposta, não capacidade demonstrada pelo código atual. O estado geral é de protótipo com partes implementadas e lacunas de integração, configuração, qualidade e implantação.

## 2. Arquitetura realmente implementada

A arquitetura observada combina:

- **API:** FastAPI, com routers de autenticação, usuários, lembretes e comandos.
- **Regras de negócio:** serviços de usuário, autenticação, lembretes e música.
- **Persistência:** modelos SQLAlchemy e repositórios para usuários e lembretes.
- **Comandos:** interpretador por regras, validador e dispatcher.
- **IA:** provedores com interface comum, serviço, seleção de provedor, construtor de prompt e parser de respostas.
- **Interface:** aplicação web estática e módulos JavaScript.

A separação em camadas é uma base útil, porém parcial. Configuração e criação de dependências estão distribuídas; algumas integrações são instanciadas em módulos ou serviços; e a ligação da IA com as rotas de comando não foi confirmada. `main.py` cria a aplicação, registra routers e cria tabelas diretamente no startup.

### Diagrama de componentes e dependências

```text
Frontend estático
 ├── login.js / auth.js ───────────────> /auth/login
 └── api.js / voice.js ────────────────> /commands/
                                            │
                                            ▼
                                     command_routes
                                            │
                                  interpreter / dispatcher
                                     │               │
                                     ▼               ▼
                              reminder_service   music_service
                                     │               │
                              repositories     YouTubeProvider
                                     │
                                     ▼
                              SQLAlchemy models
                                     │
                                     ▼
                               Banco configurado*

AIService ──> BaseAIProvider ──> GeminiAIProvider / FakeAIProvider
     └──────> IAResponseParser ──> Interpretation_AI

* A conexão é definida por DATABASE_URL do ambiente. O uso efetivo de PostgreSQL
  foi declarado/documentado, mas não verificado em servidor em execução.
```

## 3. Estrutura de diretórios e responsabilidades

Estrutura baseada nos arquivos encontrados. `.env`, `.venv`, caches e `.git` foram excluídos da inspeção de conteúdo.

```text
ATLAS0.1/
├── AGENT.md                         # Visão e comportamento esperado do assistente
├── README.md                        # Descrição, tecnologias e instruções de execução
├── requirements.txt                 # Dependências e versões declaradas
├── backend/
│   └── app/
│       ├── ai/
│       │   ├── providers/
│       │   │   ├── base.py           # Interface comum de provedor
│       │   │   ├── fake.py           # Provedor simulado
│       │   │   ├── gemini.py         # Integração Gemini
│       │   │   └── parser.py         # Parsing/validação de resposta IA
│       │   ├── prompt_builder.py     # Carregamento/cache de instruções
│       │   └── router.py             # Seleção de provedor
│       ├── config/config.py          # Leitura de configuração YouTube
│       ├── core/dependencies.py      # Dependências de serviços
│       ├── database/
│       │   ├── base.py               # Base declarativa SQLAlchemy
│       │   └── connection.py         # Engine, sessões e dependência DB
│       ├── dispatcher/dispatcher.py  # Encaminhamento de comandos
│       ├── interpreter/interpreter.py# Interpretação determinística
│       ├── models/                   # Entidades ORM User e Reminder
│       ├── providers/                # Integrações externas, incluindo YouTube
│       ├── repositories/             # Acesso a dados de usuários e lembretes
│       ├── routes/                   # Endpoints FastAPI
│       ├── schemas/                  # Contratos e validações Pydantic
│       ├── security/                 # Hash de senha, JWT e autenticação
│       ├── services/                 # Regras de negócio
│       ├── validators/               # Validação de comandos
│       ├── pytest/                   # Testes encontrados
│       └── main.py                   # Inicialização e registro de routers
└── frontend/
    ├── css/style.css                 # Estilos
    ├── img/circuloIA.png             # Imagem da interface
    ├── js/
    │   ├── api.js                    # Envio de comandos à API
    │   ├── auth.js                   # Login/token
    │   ├── login.js                  # Comportamento da tela de login
    │   ├── music.js                  # Player YouTube
    │   ├── script.js                 # Inicialização do frontend
    │   └── voice.js                  # Reconhecimento/síntese de voz
    ├── index.html                    # Interface principal
    └── login.html                    # Tela de login
```

Também foram vistos `.idea` e `.pytest_cache`; não foram analisados em detalhe. Não foram identificados arquivos evidentes de Docker, migrações ou implantação.

## 4. Fluxo de funcionamento do sistema

1. O README instrui iniciar a API por `uvicorn backend.app.main:app --reload`.
2. `backend/app/main.py` cria a aplicação, configura CORS, registra routers e, no startup, chama `Base.metadata.create_all(bind=engine)`.
3. O frontend envia credenciais ao endpoint de autenticação e guarda o token.
4. O módulo de voz reconhece fala no navegador e envia texto ao backend via API JavaScript.
5. A rota de comandos recebe o texto e o fluxo de interpretação/dispatch o encaminha ao serviço correspondente.
6. Os comandos de lembrete passam por serviços e repositórios até o SQLAlchemy.
7. O fluxo de música usa serviço e provedor YouTube; o frontend tenta carregar o vídeo no player.
8. A camada de IA tem componentes próprios, mas sua participação nesse fluxo não foi confirmada.

O fluxo acima é inferido pela leitura dos arquivos, não executado.

## 5. Integrações e provedores de IA existentes

### Inteligência artificial

- `BaseAIProvider` define o método assíncrono `generate(prompt)`.
- `GeminiAIProvider` usa o SDK `google-genai`, lê `GEMINI_API_KEY` do ambiente e declara o modelo `gemini-3.8-flash`.
- `FakeAIProvider` devolve resposta simulada.
- `AIRouter` seleciona um provedor registrado pelo nome.
- `AIService` solicita geração e encaminha a resposta ao parser.
- `IAResponseParser` converte JSON e valida com `Interpretation_AI`.
- `PromptBuilder` lê instruções Markdown, mantém cache em memória e calcula versão hash.

A abstração permite adicionar outros provedores, mas não foi encontrado outro provedor real além do Gemini. A seleção configurável, o fallback automático e a integração da IA com os endpoints de comando não foram confirmados. O provedor falso não constitui, por si só, modo offline completo. A chamada ao Gemini depende de rede e chave.

### Outras integrações

- **YouTube:** provedor de busca de música, dependente de configuração ambiental.
- **Web Speech API:** reconhecimento e síntese de voz no navegador, dependentes de suporte e permissões.
- **YouTube IFrame API:** player carregado pela página principal.

## 6. Estado do banco de dados e persistência

`backend/app/database/connection.py` lê `DATABASE_URL`, cria o engine SQLAlchemy e define `SessionLocal`; `get_db()` fecha a sessão após uso. Não foi lida nem registrada a URL real. `requirements.txt` declara `psycopg`, e o README cita PostgreSQL, mas o banco configurado e sua disponibilidade não foram confirmados.

Os modelos encontrados são `User` e `Reminder`. O lembrete contém chave estrangeira para usuário, título, descrição, horário, estado de conclusão e data de criação. Há repositórios para usuários e lembretes. A estratégia de commit/transações depende desses repositórios e não foi validada em execução.

O startup usa `Base.metadata.create_all`; não foram encontrados arquivos de migração. Isso não fornece histórico controlado para evolução do esquema.

## 7. Testes existentes e lacunas

Foram encontrados testes de:

- Provedor Gemini e provedor falso.
- Serviço, seleção e parsing de IA.
- Construção de prompts.
- Schema de interpretação.
- Validação e parsing de comandos.
- Integração com YouTube.

Os testes estão em `backend/app/pytest/`, nome de diretório cuja descoberta automática pode depender de configuração. Nenhum teste foi executado. Portanto, não há confirmação de aprovação, cobertura ou integração em ambiente. Não foram identificados testes evidentes para autorização integral, fluxo de autenticação/API, persistência integrada ou frontend ponta a ponta.

## 8. Problemas técnicos encontrados, classificados por prioridade

As prioridades abaixo são avaliações estáticas; não foram confirmadas em produção.

| Prioridade | Problema e evidência | Impacto | Recomendação |
|---|---|---|---|
| **CRÍTICO** | `connection.py` passa `DATABASE_URL` diretamente a `create_engine`; validação prévia não está visível. | Configuração ausente/inválida pode impedir inicialização. | Validar configuração e emitir erro claro sem incluir valores secretos. |
| **ALTO** | `main.py` cria tabelas no startup; migrações não foram identificadas. | Mudanças de esquema sem histórico/aplicação controlada. | Adotar migrações versionadas antes de evoluir o esquema persistente. |
| **ALTO** | `auth.js` usa `sessionStorage`, `login.js` grava também em `localStorage` e `api.js` lê `localStorage`. | Estado duplicado e exposição do token a scripts da origem. | Definir uma estratégia única de sessão e armazenamento, adequada ao modelo de implantação. |
| **ALTO** | Subsistema de IA existe, mas ligação com rota/dispatcher não foi confirmada. | Capacidade pode estar isolada e indisponível no uso real. | Tornar explícita a integração e definir falhas e fallback. |
| **MÉDIO** | CORS fixo para duas origens locais em `main.py`. | Pode bloquear clientes de outros ambientes ou levar a configuração inadequada. | Tornar origens configuráveis por ambiente. |
| **MÉDIO** | URL da API fixa em `frontend/js/api.js` e `auth.js`. | Frontend acoplado ao ambiente local. | Externalizar URL base por ambiente. |
| **MÉDIO** | Resultado do backend não parece alimentar claramente a interface ou a síntese de voz. | O usuário pode não receber retorno adequado após enviar comando. | Definir e integrar contrato de resposta. |
| **MÉDIO** | Player pode ser usado antes de estar pronto (`frontend/js/music.js`). | Corrida de inicialização pode falhar reprodução. | Coordenar estado de prontidão do player. |
| **BAIXO** | `AIRouter` usa `print`; `prompt_builder.py` importa tipo interno do SDK aparentemente não usado. | Ruído de log e acoplamento desnecessário. | Revisar logging e imports. |
| **BAIXO** | Nome `command_scherma.py` aparenta erro; testes em diretório `pytest`. | Atrito de manutenção e possível descoberta irregular. | Padronizar nomenclatura e descoberta da suíte. |

## 9. Funcionalidades implementadas, parciais e planejadas

| Funcionalidade | Estado | Evidência/observação |
|---|---|---|
| API FastAPI, routers e rota raiz | **IMPLEMENTADA** | `backend/app/main.py` |
| Hash de senha | **IMPLEMENTADA** | `backend/app/security/password.py` |
| Login e emissão de JWT | **PARCIALMENTE IMPLEMENTADA** | `routes/auth_routes.py`, `services/auth_service.py`, `security/jwt.py`; fluxo não executado |
| Operações de usuário | **PARCIALMENTE IMPLEMENTADA** | `routes/user_routes.py`, `services/user_service.py`, `repositories/user_repository.py` |
| Operações de lembrete | **PARCIALMENTE IMPLEMENTADA** | `routes/reminder_routes.py`, serviços, repositório, modelo |
| Interpretação e dispatch de comandos | **PARCIALMENTE IMPLEMENTADA** | `interpreter.py`, `dispatcher.py`, `command_validator.py` |
| Busca de música no YouTube | **PARCIALMENTE IMPLEMENTADA** | `youtube_provider.py`, `music_service.py` |
| Voz no navegador | **PARCIALMENTE IMPLEMENTADA** | `frontend/js/voice.js`; depende de browser e permissões |
| Player YouTube | **PARCIALMENTE IMPLEMENTADA** | `frontend/js/music.js`, `frontend/index.html` |
| Abstração e seleção de provedores IA | **PARCIALMENTE IMPLEMENTADA** | `ai/providers/base.py`, `ai/router.py`; ligação principal não confirmada |
| Geração Gemini | **PARCIALMENTE IMPLEMENTADA** | `ai/providers/gemini.py`; depende de chave e serviço externo |
| Parsing estruturado da resposta IA | **IMPLEMENTADA COMO COMPONENTE** | `ai/providers/parser.py`, `schemas/ai_interpretation_schema.py`; uso na API não confirmado |
| Memória contextual persistente | **PLANEJADA** | Visão em `AGENT.md`; implementação não identificada |
| Operação em segundo plano/notificações | **PLANEJADA** | `AGENT.md`; worker/scheduler não identificado |
| WhatsApp, mobile, tablet, Android Auto | **PLANEJADAS** | `AGENT.md`; clientes não identificados |
| PWA | **NÃO IDENTIFICADA** | Manifest/service worker não encontrados |
| Migrações | **NÃO IDENTIFICADAS** | `create_all` no startup; arquivos de migração não encontrados |
| Docker/implantação automatizada | **NÃO IDENTIFICADOS** | Arquivos de infraestrutura não encontrados |

## 10. Dívidas técnicas

- Configurações e URLs distribuídas entre ambiente e código.
- Persistência sem migrações identificadas.
- Ligação entre IA e fluxo de comandos não confirmada.
- Tratamento de erros e logging sem padrão global visível.
- Retorno do backend pouco integrado à interface.
- Token duplicado entre `localStorage` e `sessionStorage`.
- Testes sem evidência de execução, cobertura ou integração contínua.
- README possivelmente desatualizado em relação aos módulos recentes.
- Memória, sincronização, notificações e operação em segundo plano ainda sem implementação identificada.

## 11. Recomendações de evolução

1. Documentar contratos dos endpoints e o fluxo real de autenticação/autorização.
2. Centralizar configurações e validar requisitos de inicialização.
3. Definir migrações antes de evoluir o esquema persistente.
4. Consolidar o fluxo entre interpretador, validador, dispatcher e serviços.
5. Integrar IA por dependências explícitas e especificar falhas, fallback e modo offline.
6. Definir política de sessão e autorização compatível com dados pessoais.
7. Completar o ciclo da interface: comando, resposta, feedback visual e voz.
8. Organizar testes com descoberta previsível e cobrir API, autorização e integrações.
9. Atualizar documentação para distinguir capacidades atuais de objetivos futuros.

As recomendações não foram implementadas.

## 12. Dúvidas ainda não resolvidas

- A IA deve interpretar comandos, conduzir conversas abertas ou ambos?
- A memória deve armazenar conversas completas ou apenas fatos selecionados?
- Quais endpoints exigem autenticação, especialmente os de usuários?
- O uso principal será local ou hospedado remotamente?
- O frontend seguirá em JavaScript simples ou há direção definida para framework/mobile?
- Quais integrações são prioritárias: lembretes, música, WhatsApp, desktop ou Android Auto?
- Gemini e o modelo declarados são escolhas atuais ou experimentais?
- Qual comportamento é esperado quando IA, banco ou YouTube estiverem indisponíveis?

## 13. Evidências e caminhos dos arquivos analisados

Caminho-base do repositório: `C:\Users\isaia\PycharmProjects\ATLAS0.1`.

### Documentação e dependências

- `README.md` — visão, tecnologias e instruções de execução.
- `AGENT.md` — visão conceitual e comportamento esperado.
- `AGENTS.md` — regras de governança e autorização para agentes de engenharia.
- `CONTRATO_IA.md` — contrato JSON v1.0 da camada de IA (`conversation`, `clarification`, `action`).
- `docs/ARCHITECTURE_DECISIONS.md`, `docs/ATLAS_VISION.md`, `docs/PROJECT_HISTORY.md`, `docs/ROADMAP.md` — decisões arquiteturais (`ADR-001`..`ADR-011`), visão futura, histórico e roadmap.
- `.env.example` — modelo sem segredos das variáveis de ambiente esperadas.
- `requirements.txt` — dependências e versões declaradas.

### Inicialização, banco e configuração

- `backend/app/main.py` — criação do FastAPI, CORS, routers e `create_all`.
- `backend/app/config/config.py` — leitura da configuração YouTube.
- `backend/app/database/connection.py` — engine, URL ambiental e sessões.
- `backend/app/database/base.py` — base declarativa.
- `backend/app/models/user.py`, `backend/app/models/reminder.py`, `backend/app/models/conversation.py`, `backend/app/models/memory.py` — entidades ORM.
- `backend/app/repositories/user_repository.py`, `backend/app/repositories/reminder_repository.py`, `backend/app/repositories/conversation_repository.py`, `backend/app/repositories/memory_repository.py` — acesso a dados.

### Backend, segurança e comandos

- `backend/app/routes/auth_routes.py`, `user_routes.py`, `reminder_routes.py`, `command_routes.py`, `conversation_routes.py`, `memory_routes.py` — endpoints.
- `backend/app/services/auth_service.py`, `user_service.py`, `reminder_service.py`, `music_service.py`, `conversation_service.py`, `memory_service.py` — lógica de negócio.
- `backend/app/security/auth.py`, `jwt.py`, `password.py`, `privacy.py` — autenticação, token, hash, detecção/sanitização de segredos.
- `backend/app/interpreter/interpreter.py` — interpretação determinística.
- `backend/app/dispatcher/dispatcher.py` — despacho.
- `backend/app/validators/command_validator.py` — validação de comandos.
- `backend/app/schemas/` — contratos Pydantic, incluindo `command_scherma.py`, `ai_interpretation_schema.py`, `conversation_schema.py` e `memory_schema.py`.
- `backend/app/providers/youtube_provider.py` — busca externa de música.
- `backend/app/core/dependencies.py` — dependências para música.

### IA

- `backend/app/ai/exceptions.py` — hierarquia de exceções da camada de IA (`AIError`, `AIConfigurationError`, `AIAuthenticationError`, `AIRateLimitError`, `AITimeoutError`, `AIProviderUnavailableError`, `AIInvalidResponseError`).
- `backend/app/ai/temporal_context.py` — construção de contexto temporal (data, dia da semana, hora, ISO e fuso horário via `TIMEZONE`).
- `backend/app/ai/providers/base.py`, `gemini.py`, `fake.py`, `parser.py` — provedores e parser.
- `backend/app/ai/router.py` — seletor de provedor.
- `backend/app/ai/prompt_builder.py` — carregamento e cache de prompt.
- `backend/app/services/ai_service.py` — coordenação geração/parsing e injeção de instruções completas + contexto temporal.

### Frontend

- `frontend/index.html`, `frontend/login.html`, `frontend/register.html` — páginas (revisadas e comentadas nas Fases 5 e 5.1 para manutenção futura, com card de Alarme documentado como placeholder futuro).
- `frontend/js/api.js`, `auth.js`, `login.js`, `register.js`, `script.js`, `voice.js`, `music.js` — módulos HTTP, sessão/JWT único, login, cadastro, orquestração chat+voz, voz e player YouTube (revisados e comentados para indicar pontos de extensão).
- `frontend/css/style.css`, `frontend/img/circuloIA.png` — apresentação visual.

### Testes encontrados

- `backend/app/pytest/test_ai_integration.py`
- `backend/app/pytest/test_ai_interpretation_schema.py`
- `backend/app/pytest/test_ai_router.py`
- `backend/app/pytest/test_ai_service.py`
- `backend/app/pytest/test_ai_service_prompt_flow.py`
- `backend/app/pytest/test_auth_and_users.py`
- `backend/app/pytest/test_command_validator.py`
- `backend/app/pytest/test_dependencies.py`
- `backend/app/pytest/test_gemini_error_handling.py`
- `backend/app/pytest/test_gemini_provider.py`
- `backend/app/pytest/test_parse_conversation.py`
- `backend/app/pytest/test_prompt_builder.py`
- `backend/app/pytest/test_fake.py`
- `backend/app/pytest/test_command_routes.py`
- `backend/app/pytest/test_command_pipeline_e2e.py`
- `backend/app/pytest/test_brain_e2e.py`
- `backend/app/pytest/test_conversation_continuity.py`
- `backend/app/pytest/test_frontend_api_contract.py`
- `backend/app/pytest/teste_provide_youtube.py`

## 14. Plano de preparação da documentação permanente para o OpenCode

1. Definir um documento de orientação principal com arquitetura real, convenções, comandos e limites de trabalho.
2. Preparar um mapa de módulos, responsabilidades, pontos de entrada, dependências e fluxos, sempre ligado a caminhos de arquivos.
3. Registrar decisões arquiteturais confirmadas sobre banco, migrações, autenticação, provedores IA, memória e clientes.
4. Manter uma tabela separando estado implementado, parcial, planejado e não identificado, com evidências verificáveis.
5. Definir instruções para o OpenCode sobre segurança, arquivos sensíveis, comandos permitidos e política de testes, migrações e serviços externos.
6. Listar decisões pendentes para que não sejam tratadas como requisitos confirmados.
7. Revisar caminhos, comandos e afirmações contra o repositório vigente antes de disponibilizar a documentação.

Este plano é preparatório. Nenhum outro arquivo do projeto foi alterado durante a auditoria.

---

## 15. Atualização incremental da auditoria (03/12/2026)

Esta seção registra a atualização incremental realizada em **03/12/2026** sobre a branch `integrando-ia`, preservando o diagnóstico histórico original de 29/11/2026 (Seções 1–14) e incorporando as entregas pós-auditoria, a limpeza do histórico Git e as correções críticas de controle de acesso e JWT executadas após autorização do usuário.

### 15.1 Contexto, delta Git e higienização do histórico

- **Baseline original:** código em `e55365c` (28/11/2026, antigo `b3d17eb`) e publicação da auditoria em `b417852` (29/11/2026, antigo `f0c7938`).
- **Commits pós-auditoria na branch `integrando-ia` (hashes após reescrita do histórico):**
  1. `3df21c5` (30/11/2026): integração da IA em `POST /commands/`, criação de `CONTRATO_IA.md`, evolução do `PromptBuilder` e `AIService`, refatoração do `Interpreter`, criação de `test_command_routes.py`, remoção de `teste_command.py` e atualização inicial de testes de IA.
  2. `ad71b3e` (01/12/2026): configuração de `PromptBuilder("AGENT.md", "CONTRATO_IA.md")` em `backend/app/core/dependencies.py`.
  3. `4abc7ca` (02/12/2026): centralização inicial de variáveis de ambiente em `backend/app/config/config.py`, consumido por `database/connection.py` e `ai/providers/gemini.py`.
  4. `756884d` (02/12/2026): integração do `AIRouter` em `backend/app/core/dependencies.py` com adição de `test_dependencies.py` e atualização de `test_ai_router.py`.
  5. `6c8a000` (03/12/2026): adição de `last_prompt` em `backend/app/ai/providers/fake.py` e `backend/app/pytest/test_ai_service_prompt_flow.py`.
- **Branches identificadas:** `integrando-ia` (ativa), `master` (`1e37f50`), `feat/equipe-agentes` (`c376c20`, contendo apenas `.agents/` e `rodar_equipe.ps1`), `list` e `r`.
- **Limpeza do histórico Git (`.env`):** a auditoria detectou que `.env` havia sido rastreado nos commits iniciais antes da remoção em `Stop tracking .env`. Em **03/12/2026**, o histórico de todas as branches locais foi reescrito com `git-filter-repo --force --invert-paths --path .env` e sincronizado no remoto `origin` (`master`, `integrando-ia`, `feat/equipe-agentes`), mantendo o `.env` local intacto e ignorado via `.gitignore`.
  - **Alerta obrigatório de segurança:** a limpeza do histórico não invalida eventuais cópias/caches anteriores no remoto; todas as chaves/credenciais que existiram nos commits antigos devem ser **rotacionadas**.

### 15.2 Funcionalidades implementadas pós-auditoria (`ATLAS0.1`)

1. **Fluxo híbrido `Interpreter` -> `AIService` em `POST /commands/` (`3df21c5`):** `backend/app/routes/command_routes.py` (`execute_command` como `async def`) tenta primeiro `interpreter.interpret()`; ao receber `None`, aciona `get_ai_service().generate()`, tratando `conversation`, `clarification` e `action` -> `CommandValidator` -> `Dispatcher`.
2. **Contrato formal de IA (`3df21c5`):** `CONTRATO_IA.md` v1.0 definiu o schema de saída JSON e operações permitidas (`lembrete` e `musica/tocar`).
3. **`PromptBuilder` multi-documento com cache TTL/mtime e hash SHA-256 (`3df21c5`, `ad71b3e`, `6c8a000`):** lê `AGENT.md` e `CONTRATO_IA.md`, gera `AgenteSnapshot` imutável e injeta no `AIService`.
4. **Roteamento de provedores em `dependencies.py` (`756884d`):** `get_ai_service()` usa `AIRouter` com `DEFAULT_AI_PROVIDER`.
5. **Centralização parcial de configuração (`4abc7ca` + 03/12/2026–04/12/2026):** `backend/app/config/config.py` centraliza variáveis de YouTube, banco de dados, JWT (`JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` = `10080` min / 7 dias) e IA (`GEMINI_API_KEY`, `GEMINI_MODEL` padrão `gemini-3.5-flash-lite`, `GEMINI_FALLBACK_MODELS` padrão `("gemini-3.1-flash-lite",)`, `GEMINI_TIMEOUT_SECONDS`, `DEFAULT_AI_PROVIDER`, `TIMEZONE`).
6. **Controle de acesso/ownership em `/users`, expiração de JWT e `.env.example` (03/12/2026 — commit `be180ae`):**
   - `backend/app/routes/user_routes.py` e `backend/app/services/user_service.py`: `GET /users/{user_id}`, `GET /users/`, `PUT /users/{user_id}` e `DELETE /users/{user_id}` agora exigem `Depends(get_current_user_id)` e ownership (`403 Forbidden` para acesso cruzado; `GET /users/` retorna apenas o próprio usuário autenticado); `POST /users/` e `PUT /users/{user_id}` tratam e-mail duplicado com `409 Conflict`.
   - `backend/app/security/jwt.py` e `backend/app/security/auth.py`: reativada claim `exp` (padrão 7 dias, configurável via `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`) + `iat`, e `jwt.decode` passa a exigir `options={"require": ["exp", "sub"]}`.
   - `.env.example`: criado na raiz com placeholders sem valores secretos (atualizado com `GEMINI_MODEL`, `GEMINI_FALLBACK_MODELS` e `GEMINI_TIMEOUT_SECONDS`).
7. **Fase 1 — Finalização da integração da IA (03/12/2026 — commit `7553ba5`):**
   - **Instruções completas e cache preservado no `AIService`:** `backend/app/core/dependencies.py` passa a reutilizar uma instância compartilhada `_PROMPT_BUILDER = PromptBuilder("AGENT.md", "CONTRATO_IA.md")`; `backend/app/ai/prompt_builder.py` removeu o import interno morto `_gaos` e passou a rejeitar lista vazia de arquivos ou documentos vazios; `AIService.generate()` valida `snapshot.instructions` antes de consultar o provedor.
   - **Tratamento de erros da Gemini e mapeamento HTTP:** criado `backend/app/ai/exceptions.py`; `GeminiAIProvider` (`backend/app/ai/providers/gemini.py`) passou a aceitar `GEMINI_MODEL` e `GEMINI_TIMEOUT_SECONDS` configuráveis, aplicar `asyncio.wait_for(..., timeout=...)`, solicitar `response_mime_type="application/json"` via `GenerateContentConfig`, mapear `APIError` (`401`/`403` -> `AIAuthenticationError`, `429` -> `AIRateLimitError`, demais -> `AIProviderUnavailableError`), timeout -> `AITimeoutError`, falhas de rede -> `AIProviderUnavailableError` e resposta vazia -> `AIInvalidResponseError`; `AIService` converte `json.JSONDecodeError`/`ValidationError` do parser em `AIInvalidResponseError`; `backend/app/routes/command_routes.py` mapeia essas exceções para HTTP `504`, `429`, `502` e `503`.
   - **Contexto temporal (`CONTRATO_IA.md` §5.5):** criado `backend/app/ai/temporal_context.py` (`build_temporal_context`), usando `TIMEZONE` de `config.py` (`America/Sao_Paulo`, com fallback para `UTC` se inválido) e injetado no prompt do `AIService` com data (`YYYY-MM-DD`), dia da semana em português, horário atual, ISO 8601 com offset e fuso horário.
8. **Revisão do fluxo `/commands/`, validação estrita, contratos e testes E2E (03/12/2026–04/12/2026 — commit `bd9512f`):**
   - **Revisão de `backend/app/routes/command_routes.py`:** rejeição explícita de texto vazio ou apenas espaços (`400`) antes do `Interpreter`/`AIService`; prioridade estrita do `Interpreter`; tratamento de `conversation` (`tipo="conversa"`), `clarification` e `action`; execução de `CommandValidator.validate()` e `Dispatcher.dispatch()` dentro do `try/except` com `jsonable_encoder(e.errors())` em `ValidationError` (`422`) para serializar `ValueError` de `@model_validator`; preservação de `HTTPException` (`404`/`403`/`401` dos services), `Depends(get_current_user_id)` e repasse estrito de `user_id` (ownership).
   - **Validação estrita e contratos:** remoção de `remind_at` duplicado e adição de `ConfigDict(from_attributes=True)` em `ReminderResponse` (`backend/app/schemas/reminder_schema.py`); `@model_validator` com `.strip()` e exigência de `musica` ou `artist` em `MusicCommandData` + criação de `MusicIdData` e envelope único `CommandResponse` (`backend/app/schemas/command_scherma.py`); remoção das ações não implementadas `("musica", "buscar")` e `("musica", "parar")` em `CommandValidator` (`backend/app/validators/command_validator.py`) com preservação tipada de `data`; `Dispatcher` (`backend/app/dispatcher/dispatcher.py`) rejeitando comandos `None` ou não suportados com `ValueError` explícito e retornando `CommandResponse` padronizado (retrocompatível com `frontend/js/api.js` e `music.js` via `tipo == "musica"` e `musica_id.video_id`, e usando `alvo = musica or artist` para evitar `"None!"` quando apenas o artista é informado).
   - **Testes:** isolamento de `backend/app/pytest/test_command_routes.py` (trocado `backend.app.main.app` por `FastAPI()` local para não disparar `startup`/`create_all` no PostgreSQL real, e adicionado teste de entrada vazia/espaços), atualização de `backend/app/pytest/test_command_validator.py` e criação de `backend/app/pytest/test_command_pipeline_e2e.py` (SQLite em memória `StaticPool`, cobrindo auth/expiração, ownership estrito de lembretes, fluxo completo `Interpreter`/`AIService` -> `CommandValidator` -> `Dispatcher`, `musica/tocar` e bloqueio de comandos inválidos sem executar o `Dispatcher`).
9. **Fase 3 — Testar o cérebro, ajuste de modelo Gemini e fallback automático (04/12/2026 — commit `87b60f6`):**
   - **Suíte E2E offline (`backend/app/pytest/test_brain_e2e.py`):** 28 testes E2E isolados com `FastAPI()` local, SQLite em memória (`StaticPool`), `AIService` real, `PromptBuilder("AGENT.md", "CONTRATO_IA.md")`, `IAResponseParser` real, `clock` fixo em `2026-12-03T20:00:00-03:00` (`America/Sao_Paulo`), `GeminiAIProvider` real com client mockado nos cenários de erro, `FakeMusicService` e spies em `CommandValidator` e `Dispatcher`, cobrindo todos os 12 cenários: conversas comuns, Q&A, lembretes (`criar`, `listar`, `atualizar`, `deletar`), música (`tocar` com música+artista e só artista), informações incompletas, ambiguidades de horário, datas relativas, JSON inválido, indisponibilidade da Gemini (`504`/`429`/`503`/`502`), comandos não implementados, garantia `CommandValidator -> Dispatcher` e fluxo completo com auth/ownership.
   - **Diagnóstico ao vivo na API Gemini e correção de modelo + fallback:** a primeira bateria ao vivo com `gemini-3.8-flash` registrou **0/8 respostas** (3 `APIError 503` e 5 timeouts de `30.0s`, validando o tratamento `503`/`504` sem ações espúrias). A sondagem de modelos ativos identificou `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite` e `gemini-4-hydrogen` operacionais; uma nova bateria ao vivo completa com `gemini-3.5-flash-lite` obteve **8/8 cenários aprovados** (`0.86s`–`4.83s`), validando conversa, Q&A, cálculo de data relativa (`2026-12-05T20:00:00`), música (`Tempo Perdido` / `Legião Urbana`), esclarecimentos (`08:00` vs `20:00`) e recusa segura de alarme não implementado. Com base nisso, `GEMINI_MODEL` padrão foi atualizado para `gemini-3.5-flash-lite` (`config.py`, `.env.example`) e `GeminiAIProvider` ganhou fallback automático configurável via `GEMINI_FALLBACK_MODELS` (`gemini-3.1-flash-lite`) para `AITimeoutError`, `AIRateLimitError` e `AIProviderUnavailableError`, com 5 novos casos em `test_gemini_error_handling.py`.
10. **Fase 4 — Continuidade de conversa, memória básica e privacidade (04/12/2026 — commit `ac92880`):**
    - **Contrato e montagem de prompt (`backend/app/services/ai_service.py`, `CONTRATO_IA.md`):** `AIService.generate(prompt, history=..., memories=...)` passou a injetar `Memórias relevantes do usuário:` (até `5` itens por padrão) e `Histórico recente da conversa:` (respeitando teto de `4000` chars em ordem cronológica), preservando formato 100% idêntico quando `history` e `memories` são `None`/`[]`; `CONTRATO_IA.md` (§3.2 e §7) orienta combinar histórico de `clarification` e memórias com a resposta complementar para gerar a `action` completa.
    - **Configuração e privacidade (`backend/app/config/config.py`, `.env.example`, `backend/app/security/privacy.py`):** adicionados `CONVERSATION_HISTORY_LIMIT` (`12`), `CONVERSATION_HISTORY_MAX_CHARS` (`4000`) e `MEMORY_MAX_ITEMS_IN_PROMPT` (`5`) com validação `> 0`; `privacy.py` detecta segredos (JWT, `Bearer`, `AIza...`, `sk-...`, URLs com credenciais, declarações explícitas de senha/token/chave) via `contains_sensitive_secret` e sanitiza o histórico com `[CONTEUDO_SENSIVEL_OMITIDO]` via `sanitize_for_history`.
    - **Modelos, serviços e rotas (`/conversations`, `/memories`, `/commands/`):** criados `Conversation` (`conversations`), `ConversationMessage` (`conversation_messages`, `CASCADE`) e `UserMemory` (`user_memories`), registrados em `backend/app/main.py`; implementados repositórios, schemas, `ConversationService` (`get_or_create_conversation`, `get_recent_history_for_ai`, `record_turn`, `awaiting_clarification`), `MemoryService` (`save_memory` com bloqueio `HTTP 400` para segredos e upsert por `memory_key`, `extract_and_store_from_message`, `retrieve_relevant_memories` com filtro de `expires_at` e ordenação por relevância lexical + recência) e endpoints `/conversations` e `/memories` com ownership estrito (`404`/`403`). `CommandRequest`/`CommandResponse` (`command_scherma.py`) e `command_routes.py` passaram a trafegar `conversation_id` e `save_memory` (respeitando `private_mode` e preservando modo unitário quando `db is None`).
    - **Testes e validação ao vivo:** criado `backend/app/pytest/test_conversation_continuity.py` (6 testes cobrindo UUID de conversa, `clarification` -> `action`, isolamento entre conversas/usuários, limites de histórico, memória/expiração e privacidade) e atualizados `test_command_routes.py`, `test_command_pipeline_e2e.py` e `test_brain_e2e.py` (**114 passed** em 16 arquivos isolados); bateria multi-turno ao vivo na Gemini (`gemini-3.5-flash-lite`) aprovada (**3/3**: Conversa A Turno 1 `clarification` -> Turno 2 criação do lembrete em `2026-12-05T20:00:00` no mesmo `conversation_id`, e Conversa B isolada sem misturar assunto).
11. **Fase 5 e 5.1 — Preparar a comunicação pelo frontend, CORS configurável, cadastro e política de senha forte (04/12/2026 — commit `4d25e86`):**
    - **HTML e CSS (`frontend/index.html`, `frontend/login.html`, `frontend/register.html`, `frontend/css/style.css`):** remoção de tags sobrando em `index.html`, correção do `@import` em `style.css:1`, alinhamento da tela de login sem `alert()` (`.login-container`/`.login-card`/`.login-form` + `#login-error`), criação da tela de cadastro (`frontend/register.html`) com checklist visual em tempo real (`#password-rules`) e links bidirecionais (`.auth-switch`) entre `login.html` e `register.html`, inclusão da interface de chat por texto (`#chat-form`, `#chat-history`, `#status-indicator`, `#error-banner`, `#new-conversation-button`, `#logout-button`) e comentários didáticos indicando pontos de extensão (incluindo card de Alarme documentado como placeholder futuro do `ATLAS`).
    - **Módulos JS (`frontend/js/{auth,login,register,api,music,voice,script}.js`):** centralização de `API_BASE_URL` (`window.ATLAS_API_URL || localStorage.getItem("atlasApiUrl") || "http://127.0.0.1:8000"`) e armazenamento único de token em `localStorage` sem `console.log` de JWT (`auth.js`); helpers `validarSenhaForte()` e `fazerCadastro()` (`auth.js`) + fluxo completo em `frontend/js/register.js` (validação local, tratamento `409`/`422` em `#register-error` via `textContent` e auto-login pós-cadastro); remoção do import de `api.js` em `login.js`; guarda de sessão via `GET /auth/me` em `iniciar()`; tratamento HTTP completo em `api.js` (`401` limpa sessão e redireciona para `./login.html`, parsing de `detail` em `400`/`422`/`429`/`502`/`503`/`504`); consumo completo de `CommandResponse` (`conversa`, `clarification` com badge, `lembrete`, `musica`, `conversation_id`), recarregamento de histórico (`GET /conversations/{id}/messages`) e lembretes (`GET /reminders/get_all`), renderização segura via `textContent` (anti-XSS), fila `pendingVideoId` + `playerReady` em `music.js` e feature detection de `SpeechRecognition` + verbalização `falar()` em `voice.js`.
    - **Backend CORS, senha forte e normalização (`backend/app/config/config.py`, `.env.example`, `backend/app/main.py`, `backend/app/schemas/user_schema.py`, `backend/app/services/user_service.py`, `backend/app/services/auth_service.py`):** adicionada `CORS_ALLOW_ORIGINS` configurável por ambiente (10 origens locais padrão separadas por vírgula) e comentários orientando novos routers, middlewares e evolução do `startup` (`lifespan`/Alembic); validação de senha forte em `UserCreate` (`>= 8` caracteres, maiúscula, minúscula, número e caractere especial), validação/trimming de `name` (`<= 100` chars) e normalização de `email` (`strip().lower()`) em `user_schema.py`, `user_service.py` (garantindo `409 Conflict` em variações de caixa/espaços) e `auth_service.py`.
    - **Testes e validação:** criado `backend/app/pytest/test_frontend_api_contract.py` (2 testes iniciais de contrato Frontend-API e CORS preflight), atualizadas fixtures de senha forte nos 5 arquivos E2E/contrato e adicionados 4 novos testes de senha fraca/nome vazio/normalização de e-mail em `test_auth_and_users.py` (totalizando **125 passed** à época), `node --check` em todos os arquivos JS incluindo `register.js` (`PHASE5_1_JS_OK` / `ALL_JS_OK`) e validação E2E real no Google Chrome (`http://127.0.0.1:5500` + `http://127.0.0.1:8000` isolado) com 8 fluxos aprovados, zero erros de CORS e observação técnica de que `EmailStr` do Pydantic rejeita TLDs reservados/especiais como `.local` (`HTTP 422`), funcionando normalmente com domínios padrão (`.com`, etc.).
12. **Fase 6 — Reconhecimento de voz (STT) e modo túnel único `/app` (04/12/2026 — branch `integrando-ia`, commit `128963b` + commit de `/app`):**
    - **STT no navegador (`frontend/js/voice.js`, `frontend/js/script.js`, `frontend/index.html`, `frontend/css/style.css`):** adotada a **Web Speech API** (`SpeechRecognition`/`webkitSpeechRecognition`, `lang="pt-BR"`) combinada com verificação de contexto seguro (`window.isSecureContext`) e solicitação explícita de permissão via `navigator.mediaDevices.getUserMedia({ audio: true })` sob clique no botão `#listen-button`, encerrando todas as `tracks` (`track.stop()`) no `finally` antes de iniciar o reconhecimento.
    - **Transcrição em tempo real, envio ao cérebro e estabilidade Android:** habilitado `interimResults = true` com leitura incremental por `event.resultIndex`, ajuste `continuous = !isAndroidDevice()`, remoção do bloqueio silencioso da wake word `"atlas"` (aceitando comandos diretos e limpando prefixo opcional `"atlas"`), exibição em tempo real em `#voice-status` e `#voice-transcript` (via `textContent` com `.voice-transcript--interim`), controle de envio (`#voice-auto-send` + `#voice-send-button` para revisão manual em `#message-input`), mapeamento em português de falhas de permissão/microfone/rede em `#voice-error`, pausa/cancelamento de fala em `falar()` para evitar conflito TTS/STT, limpeza completa via `pararVoz()` ao clicar em `#new-conversation-button` ou `#logout-button` e alvos touch (`min-height: 44px`/`48px`).
    - **Modo túnel único / same-origin (`backend/app/main.py`, `frontend/js/auth.js`, `backend/app/pytest/test_frontend_api_contract.py`):** implementada `mount_frontend(target_app)` montando `frontend/` em `/app` via `StaticFiles(..., html=True)` com redirecionamento relativo `GET /app` -> `"/app/"` (`307`, preservando HTTPS atrás de túneis/proxies e mantendo `GET /` intacto), detecção automática de `window.location.origin` em `resolverApiBaseUrl()` (`auth.js`) quando acessado em `/app` ou `/app/`, e adicionado `test_mount_frontend_em_app_serve_paginas_e_deteccao_same_origin`.
    - **Validação em navegador e dispositivo real:** `node --check` (`ALL_7_JS_OK`), **126 passed** nos 17 arquivos isolados, verificação de UI e layout responsivo (`800x1280`) no Google Chrome e validação ponta a ponta confirmada pelo usuário no **tablet Android** via túnel HTTPS único (`cloudflared` -> `/app/`).

### 15.3 Reconciliação dos achados da auditoria anterior (`AUD-01`..`AUD-18`)

| ID | Descrição original | Status em 03/12/2026 | Evidência resumida |
| --- | --- | --- | --- |
| `AUD-01` | `connection.py` passa `DATABASE_URL` ao `create_engine` sem validação | **Continua pendente** | `connection.py` importa de `config.py`, mas ainda não valida `None`/formato antes de `create_engine`. |
| `AUD-02` | `Base.metadata.create_all` no startup; sem migrações | **Continua pendente** | `main.py` mantém `create_all` no evento `startup`; sem Alembic. |
| `AUD-03` | Token duplicado entre `sessionStorage` e `localStorage` no frontend | **Resolvido** | `frontend/js/auth.js` unificou o token em `localStorage` (`TOKEN_STORAGE_KEY`), removeu todos os `console.log` de JWT e eliminou a leitura morta em `sessionStorage`. |
| `AUD-04` | Subsistema de IA isolado; falta especificar falhas, fallback e modo offline | **Parcialmente resolvido** | Integrado a `POST /commands/` + `CONTRATO_IA.md` + tratamento de erros/timeout/JSON (`504`/`429`/`502`/`503`) + contexto temporal + fallback automático entre modelos Gemini; ainda sem retry automático (`tenacity`), fallback entre múltiplos provedores e modo offline completo. |
| `AUD-05` | CORS fixo para duas origens locais em `main.py` | **Resolvido** | `CORS_ALLOW_ORIGINS` configurável por ambiente em `config.py`/`.env.example` e aplicado em `main.py`, validado em `test_frontend_api_contract.py`. |
| `AUD-06` | URL base da API hardcoded em `frontend/js/api.js` e `auth.js` | **Resolvido** | `API_BASE_URL` centralizada em `frontend/js/auth.js` com override via `window.ATLAS_API_URL` ou `localStorage.getItem("atlasApiUrl")`. |
| `AUD-07` | Retorno do backend pouco integrado à interface e síntese de voz | **Resolvido** | `frontend/js/{api,script,voice}.js` consomem integralmente `CommandResponse` no `#chat-history` (via `textContent`), atualizam `#assistant-message` e card de lembretes, exibem processamento/erros e verbalizam respostas em `falar()`. |
| `AUD-08` | Race condition no player YouTube (`frontend/js/music.js`) | **Parcialmente resolvido** | Implementada fila `pendingVideoId` + `playerReady` e guarda defensiva de `#youtube-player` em `frontend/js/music.js`; o E2E no Chrome validou auth/cadastro/chat/lembretes/erros em ambiente isolado sem testar streaming real do YouTube IFrame API. |
| `AUD-09` | `AIRouter` usa `print`; import interno não usado em `prompt_builder.py` | **Parcialmente resolvido** | Import interno `_gaos` removido de `prompt_builder.py` (e `import os` morto removido de `gemini.py`); `router.py` e `interpreter.py` ainda mantêm `print()`. |
| `AUD-10` | Typo `command_scherma.py` e testes em `backend/app/pytest/` | **Parcialmente resolvido** | Novos testes `test_*.py` coletáveis da raiz; typo `command_scherma.py`, pasta `pytest/` e `teste_provide_youtube.py` seguem abertos. |
| `AUD-11` | Configuração e criação de dependências distribuídas | **Parcialmente resolvido** | `config.py` centraliza banco, YouTube, JWT e IA (`TIMEZONE`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS` ativos) e `dependencies.py` compartilha `_PROMPT_BUILDER`; porém `DB_ECHO` segue ocioso, `command_routes.py` instancia dependências no módulo e falta validação tipada unificada no startup. |
| `AUD-12` | Política de sessão, proteção de PII e matriz de auth/autorização | **Parcialmente resolvido** | `/users` protegido com JWT + ownership + `409`, `exp` obrigatório reativado (7 dias), política de senha forte em `UserCreate` e normalização de e-mail (`strip().lower()`) implementadas e testadas em `test_auth_and_users.py`; ainda faltam entropia mínima de `JWT_SECRET_KEY`, revogação/refresh, rate limiting e testes dedicados de `/reminders`. |
| `AUD-13` | Tratamento de erros e logging sem padrão global | **Continua pendente** | Sem exception handlers globais ou logger estruturado; `print` permanece em `interpreter.py` e `router.py`. |
| `AUD-14` | Consolidação `interpreter -> validator -> dispatcher -> services` e repositórios | **Parcialmente resolvido** | Fluxo unificado em `command_routes.py` e contrato `CommandValidator` <-> `Dispatcher` <-> `CommandResponse` consolidado e validado em `test_command_pipeline_e2e.py` (removidas ações `musica/buscar` e `musica/parar`); restam o bug de atualização parcial em `update_reminder_service`/`reminder_repository` e a falta de transações/rollback nos repositórios. |
| `AUD-15` | Seleção configurável de provedores, `gemini-3.8-flash`, `FakeAIProvider` e fallback | **Parcialmente resolvido** | `GEMINI_MODEL` padrão atualizado para `gemini-3.5-flash-lite` (validado **8/8 ao vivo** após falha de `gemini-3.8-flash`) com fallback automático via `GEMINI_FALLBACK_MODELS` (`gemini-3.1-flash-lite`) em `GeminiAIProvider`; porém `AIRouter` em `dependencies.py` ainda registra apenas `"gemini"`, instancia `GeminiAIProvider()` antes do roteamento e não há fallback entre provedores distintos (ex.: local/Ollama). |
| `AUD-16` | Nenhum teste executado anteriormente; lacunas de cobertura e ausência de CI | **Parcialmente resolvido** | Suíte isolada executada e aprovada (**126 passed** em 17 arquivos isolados, incluindo `test_frontend_api_contract.py` com `/app`, `test_conversation_continuity.py`, `test_brain_e2e.py`, `test_command_routes.py`, `test_command_pipeline_e2e.py`, `/auth`, `/users` com senha forte/normalização de e-mail, contexto temporal e erros/fallback da Gemini) + `node --check` (`ALL_7_JS_OK`) + validação E2E real no Google Chrome (8 fluxos da Fase 5/5.1 + controles STT e layout `800x1280` da Fase 6, zero erros de CORS) + teste real de STT no **tablet Android** via `cloudflared` (`/app/`) + validação ao vivo **8/8** (Fase 3) e **3/3** multi-turno (Fase 4); restam `test_gemini_provider.py` e `teste_provide_youtube.py` como externos, além de ausência de CI, testes unitários JS em pipeline e unitários diretos do `Interpreter`. |
| `AUD-17` | `README.md` desatualizado e separação `ATLAS0.1` vs `ATLAS` | **Parcialmente resolvido** | Criados `AGENTS.md`, `CONTRATO_IA.md` e `docs/*` (incluindo `ADR-012`); `README.md` e `docs/ROADMAP.md` seguem defasados. |
| `AUD-18` | Questões abertas da Seção 12 | **Parcialmente resolvido** | `CONTRATO_IA.md` definiu o papel da IA (`conversation`/`clarification`/`action`) e a Fase 4 definiu no `ATLAS0.1` continuidade multi-turno via `conversation_id` e política inicial de memória/privacidade (`UserMemory`, expiração, `private_mode`, sanitização, `/conversations`, `/memories`); seguem abertas estratégia semântica (`pgvector`), hospedagem, evolução do frontend e degradação sem IA/DB/YouTube. |

### 15.4 Novos problemas identificados (ainda pendentes)

1. **[ALTO — Backend] Bugs na atualização de lembretes:** `reminder_service.py` (`if not completed: completed = reminder.completed`) impede desmarcar `completed=False`, e `reminder_repository.py` (`update_reminder`) sobrescreve campos obrigatórios quando chegam como `None`.
2. **[ALTO — IA / Segurança] `system_instruction` separado, confirmação técnica, retry e fallback multi-provedor:** a indisponibilidade ao vivo de `gemini-3.8-flash` foi endereçada alterando `GEMINI_MODEL` padrão para `gemini-3.5-flash-lite` (validado **8/8 ao vivo**) com fallback automático para `gemini-3.1-flash-lite`; ainda faltam retry com backoff (`tenacity`), fallback entre provedores distintos no `AIRouter`, separação de `system_instruction`/`response_schema`, e confirmação técnica antes de executar ações destrutivas (`lembrete/deletar`) geradas pela IA.
3. **[EVOLUÇÃO FUTURA — IA] Continuidade multi-turno implementada no `ATLAS0.1` (Fase 4); pendente apenas evolução semântica (`pgvector`) e orquestrador do `ATLAS`:** a Fase 4 resolveu a operação stateless no `ATLAS0.1` com `conversation_id`, histórico limitado por conversa no `AIService` e `UserMemory` relacional (validados em 6 testes E2E e 3/3 cenários ao vivo); permanece como evolução futura a recuperação vetorial (`pgvector`) e o `Orchestrator`/`Planner` do `ATLAS`. *(Nota menor: em `conversation_service.py:110-111`, os defaults `limit` e `max_chars` são vinculados no import time.)*
4. **[RESOLVIDO NO `ATLAS0.1` — Frontend ↔ Backend] Contratos e tratamento HTTP (pendente apenas suíte JS/E2E automatizada):** a Fase 5 resolveu os contratos em `frontend/js/{auth,api,script}.js` (consumo completo de `CommandResponse`, verificação de `response.ok`, redirecionamento `401` -> `login.html` e guarda `iniciar()` via `GET /auth/me`); resta apenas automação de testes unitários/E2E de interface no navegador.
5. **[ALTO — QA] Regressão no `Interpreter` (acoplamento de `test_command_routes.py` resolvido):** o acoplamento de `test_command_routes.py` ao `startup`/`create_all` foi **resolvido** (refatorado para `FastAPI()` local), porém o `Interpreter` continua sem testes unitários diretos após a remoção de `teste_command.py`.
6. **[MÉDIO — Arquitetura / IA] Instanciação prematura de `GeminiAIProvider` em `get_ai_service()`:** `dependencies.py` instancia `GeminiAIProvider()` por request antes de consultar `AIRouter.select_provider(DEFAULT_AI_PROVIDER)`, impedindo seleção real de outros provedores sem `GEMINI_API_KEY`.
7. **[MÉDIO — Backend] Bug na regex de horário do `Interpreter` e bloqueio de event loop:** `re.search(r"\d{1,2}(:\d{1,2})?", texto)` captura números do título antes da hora; `async def execute_command` executa SQLAlchemy e `requests.get` síncronos no event loop; `YouTubeProvider` não valida `raise_for_status()` nem `items[0]`.
8. **[RESOLVIDO NO `ATLAS0.1` — Frontend] Defeitos de UI/HTML/CSS corrigidos (mantido card de Alarme como placeholder futuro):** `style.css:1`, `login.html`, tags HTML de `index.html`, `#listen-button`, remoção de `api.js` em `login.js` e feature detection em `voice.js` foram corrigidos na Fase 5; permanece apenas o card de **Alarme** documentado em comentário HTML como placeholder planejado para o `ATLAS` futuro e a ausência de testes JS/E2E automatizados em CI.
9. **[MÉDIO/BAIXO — Segurança / Higiene] Endurecimento e modernização:** validar entropia mínima de `JWT_SECRET_KEY`, rate limiting em `/auth/login` e `/commands/`, headers HTTP de segurança, substituição de `datetime.utcnow` e `@app.on_event("startup")` (`lifespan`), e remoção de campos mortos e typos (`paser`, `command_scherma.py`). *(A validação de força mínima de senha em `UserCreate` foi resolvida na Fase 5.1.)*

### 15.5 Resultado objetivo dos testes (03/12/2026–04/12/2026)

- **Suíte segura executada (17 arquivos isolados, utilizando SQLite em memória para `/auth`, `/users`, `/conversations`, `/memories`, `/reminders` e E2E `/commands/`/`test_brain_e2e.py`/`test_conversation_continuity.py`/`test_frontend_api_contract.py` e mocks para `GeminiAIProvider`, `MusicService` e rotas isoladas):**
  `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -v backend/app/pytest/test_frontend_api_contract.py backend/app/pytest/test_conversation_continuity.py backend/app/pytest/test_brain_e2e.py backend/app/pytest/test_command_routes.py backend/app/pytest/test_command_pipeline_e2e.py backend/app/pytest/test_command_validator.py backend/app/pytest/test_gemini_error_handling.py backend/app/pytest/test_auth_and_users.py backend/app/pytest/test_ai_integration.py backend/app/pytest/test_ai_interpretation_schema.py backend/app/pytest/test_ai_router.py backend/app/pytest/test_ai_service.py backend/app/pytest/test_ai_service_prompt_flow.py backend/app/pytest/test_dependencies.py backend/app/pytest/test_fake.py backend/app/pytest/test_parse_conversation.py backend/app/pytest/test_prompt_builder.py`
  - **Resultado observado:** **126 passed, 0 failed, 0 skipped, 0 errors, 64 warnings** em `11.14s` (`pytest 9.2.0`, `Python 3.13.17`; `test_frontend_api_contract.py`: 3, `test_auth_and_users.py`: 16, demais 15 arquivos: 107).
- **Validação sintática do frontend e carregamento do backend (Fases 5, 5.1 e 6):**
  - `node --check` em `frontend/js/{auth,login,register,api,music,voice,script}.js`: `ALL_7_JS_OK` (exit code `0`).
  - `.venv\Scripts\python.exe -c "from backend.app.main import app; print('MAIN_OK')"`: `MAIN_OK` (`CORS_ALLOW_ORIGINS` com 10 origens padrão e `/app` montado via `mount_frontend`) e `compileall` em `user_schema.py`, `user_service.py` e `auth_service.py` com exit code `0`.
- **Validação ponta a ponta real no Google Chrome (`http://127.0.0.1:5500` + `http://127.0.0.1:8000` isolado com SQLite em memória e mocks de Gemini/YouTube — Fases 5, 5.1 e 6):**
  - Redirecionamento sem sessão (`index.html` -> `login.html`) e navegação `login.html` -> `register.html`.
  - Validação de senha fraca em tempo real (`"abc123"` atualizando `#password-rules` e exibindo erro em `#register-error` sem chamar a API).
  - Verificação de e-mail duplicado (`HTTP 409` `"Email já cadastrado"` com `"novo.usuario@atlas.com"`), registrando a observação técnica de que endereços `.local` retornam `HTTP 422` no `POST /users/` porque o `EmailStr` do Pydantic rejeita TLDs reservados/especiais (`.local`), funcionando normalmente com domínios padrão (`.com`, etc.).
  - Cadastro válido com `.com` (`HTTP 201`) + auto-login -> `index.html`, seguido de logout (`#logout-button`), login com senha inválida (`HTTP 401`) e login válido (`HTTP 200`).
  - Chat completo (`#chat-form`): resposta normal (`200`), clarificação multi-turno (`chat-message--clarification`), criação de lembrete + atualização de `#reminders-list`, erro simulado (`HTTP 503` em `#error-banner` preservando histórico), reload `F5` restaurando sessão (`GET /auth/me`), histórico (`GET /conversations/{id}/messages`) e lembretes (`GET /reminders/get_all`), e `#new-conversation-button`.
  - Controles da Fase 6 no Chrome e viewport tablet Android (`800x1280`): presença e alternância de `#listen-button`, `#voice-status`, `#voice-transcript`, `#voice-error`, `#voice-auto-send` e `#voice-send-button`, limpeza de estado em `#new-conversation-button` e layout sem overflow horizontal (`body: 800x1280`, `#listen-button` com `height: 51px`), além de validação ponta a ponta confirmada manualmente pelo usuário no **tablet Android** via túnel HTTPS (`cloudflared` -> `/app/`).
  - Console e rede sem erros inesperados de JS e **zero erros de CORS** (apenas os códigos HTTP esperados pelos cenários: `401`, `409`, `503` e o `422` em `.local`).
- **Baterias ao vivo contra a API real da Gemini (via `FastAPI()` local + SQLite em memória + `FakeMusicService` + `GeminiAIProvider` real):**
  - **Com `gemini-3.8-flash` (anterior):** **0/8 respostas** (`3` HTTP `503` por `APIError 503` e `5` HTTP `504` por timeout de `30.0s`), **0 HTTP `500`**, **0 vazamentos de segredos** e **0 execuções espúrias**.
  - **Com `gemini-3.5-flash-lite` (Fase 3 — 8 cenários):** **8/8 cenários aprovados** (`0.86s` a `4.83s`), validando conversa comum (`1.01s`), Q&A (`1.05s`), lembrete com data relativa (`remind_at: 2026-12-05T20:00:00`, `0.86s`), música (`Tempo Perdido` / `Legião Urbana`, `1.03s`), incompleta sem horário (`4.83s`), incompleta sem data (`0.87s`), ambiguidade de horário (`08:00` vs `20:00`, `4.66s`) e recusa segura de alarme não implementado (`3.67s`), com apenas 1 lembrete criado e 1 música chamada.
  - **Com `gemini-3.5-flash-lite` (Fase 4 — 3 cenários multi-turno):** **3/3 cenários aprovados** — Conversa A Turno 1 (`"Me lembra de estudar inglês amanhã às 8"` -> `clarification` + `conversation_id`), Conversa A Turno 2 (`"às 20 horas"` no mesmo `conversation_id` -> `lembrete/criar` com `remind_at: 2026-12-05T20:00:00`) e Conversa B Turno 1 (nova conversa sem `conversation_id` confirmando isolamento sem misturar assunto).
- **Escopo NÃO executado (para proteger ambiente/credenciais):**
  - `backend/app/pytest/test_gemini_provider.py` (1 teste): consome API externa real do Gemini.
  - `backend/app/pytest/teste_provide_youtube.py`: executa chamada real à API do YouTube no nível de módulo.

### 15.6 Separação arquitetural (`ATLAS0.1` vs `ATLAS`) e decisões preservadas

- **Implementado (`ATLAS0.1`):** FastAPI com `CORS_ALLOW_ORIGINS` configurável e frontend estático montado em `/app` (`mount_frontend`, same-origin em `resolverApiBaseUrl()`), CRUD usuários com auth/ownership e política de senha forte, CRUD lembretes com auth/ownership, login/JWT com `exp` de 7 dias, YouTube search, fluxo `Interpreter -> AIService -> AIRouter -> CommandValidator -> Dispatcher`, `PromptBuilder` multi-doc, continuidade de conversa por `conversation_id` (`conversations`/`conversation_messages` com limites configuráveis e `awaiting_clarification`), memória básica estruturada (`user_memories`/`UserMemory` com relevância lexical, recência e `expires_at`), controles de privacidade (`privacy.py`, `private_mode`/`save_memory=False`, endpoints `/conversations` e `/memories` com ownership) e UI web integrada (chat texto + voz STT via Web Speech API + `getUserMedia` com transcrição ao vivo e auto-envio/revisão, sessão `GET /auth/me`, token único em `localStorage`, fila `pendingVideoId` no player YouTube).
- **Planejado (`ATLAS` — sem implementação no código):** API Gateway, Orchestrator, Planner, Execution Manager, Tool Manager, memória semântica vetorial (`pgvector`), fallback multi-provedor/Ollama, confirmação técnica por nível de risco, workers em segundo plano/notificações, Alarme (apenas HTML estático documentado como placeholder), PWA/mobile/WhatsApp/Android Auto, WebSocket e Docker/CI.
- **Decisões preservadas:** `ADR-001` (preservar `ATLAS0.1`), `ADR-002` (separar atual vs futuro), `ADR-003`..`ADR-011` + `ADR-012` (`docs/ARCHITECTURE_DECISIONS.md`) e `CONTRATO_IA.md` v1.0.

### 15.7 Backlog priorizado e próximas missões sugeridas

- **P0 — Imediato:** Rotação das credenciais antigas pelo proprietário; `Settings` tipado + validação no `lifespan` (`AUD-01`, `AUD-11`); desacoplamento de `create_all` no startup e cobertura direta de `/reminders` (`AUD-16`).
- **P1 — Estabilização Backend & IA:** Corrigir atualização parcial de lembretes e regex de horário do `Interpreter`; adicionar `system_instruction` + `response_schema`, retry automático (`tenacity`), fallback entre provedores no `AIRouter` e confirmação para deleções via IA; factory lazy em `dependencies.py`; restaurar testes unitários diretos do `Interpreter` e cobrir erros de `YouTubeProvider`.
- **P2/P3 — Qualidade UI/E2E, Infraestrutura, Higiene e Evolução `ATLAS`:** Migrações Alembic (`AUD-02`), CI com testes automatizados de UI/JS (incluindo validação em navegador real com YouTube IFrame API para fechar `AUD-08`), padronização de `tests/` + `pytest.ini`, headers/rate limiting/entropia mínima de `JWT_SECRET_KEY`, atualização de `README.md`/`ROADMAP.md`, evolução para memória semântica (`pgvector`, `ADR-008`) e **Orquestrador** (`ATLAS` Fase 4).

**Próximas missões recomendadas (aguardando autorização):**
1. **Missão 02 — Configuração Centralizada, Lifespan e Cobertura de `/reminders` (`P0`).**
2. **Missão 03 — Estabilização de Lembretes, `Interpreter` e Camada de IA (`P1`).**
3. **Missão 05 — Alembic, CI (backend + UI/E2E), Documentação e Preparação para `ATLAS` (`P2`/`P3`).**
