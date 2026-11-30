# Auditoria técnica completa — ATLAS

**Data da auditoria:** 29/11/2026  
**Escopo:** inspeção estática do repositório ATLAS0.1 e consolidação das evidências observadas. Não foram executados testes, migrações ou comandos de implementação. O conteúdo de `.env` e de arquivos de credenciais não foi consultado. Nenhuma conclusão confirma execução em ambiente ativo.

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
- `requirements.txt` — dependências e versões declaradas.

### Inicialização, banco e configuração

- `backend/app/main.py` — criação do FastAPI, CORS, routers e `create_all`.
- `backend/app/config/config.py` — leitura da configuração YouTube.
- `backend/app/database/connection.py` — engine, URL ambiental e sessões.
- `backend/app/database/base.py` — base declarativa.
- `backend/app/models/user.py`, `backend/app/models/reminder.py` — entidades ORM.
- `backend/app/repositories/user_repository.py`, `backend/app/repositories/reminder_repository.py` — acesso a dados.

### Backend, segurança e comandos

- `backend/app/routes/auth_routes.py`, `user_routes.py`, `reminder_routes.py`, `command_routes.py` — endpoints.
- `backend/app/services/auth_service.py`, `user_service.py`, `reminder_service.py`, `music_service.py` — lógica de negócio.
- `backend/app/security/auth.py`, `jwt.py`, `password.py` — autenticação, token e hash.
- `backend/app/interpreter/interpreter.py` — interpretação determinística.
- `backend/app/dispatcher/dispatcher.py` — despacho.
- `backend/app/validators/command_validator.py` — validação de comandos.
- `backend/app/schemas/` — contratos Pydantic, incluindo `command_scherma.py` e `ai_interpretation_schema.py`.
- `backend/app/providers/youtube_provider.py` — busca externa de música.
- `backend/app/core/dependencies.py` — dependências para música.

### IA

- `backend/app/ai/providers/base.py`, `gemini.py`, `fake.py`, `parser.py` — provedores e parser.
- `backend/app/ai/router.py` — seletor de provedor.
- `backend/app/ai/prompt_builder.py` — carregamento e cache de prompt.
- `backend/app/services/ai_service.py` — coordenação geração/parsing.

### Frontend

- `frontend/index.html`, `frontend/login.html` — páginas.
- `frontend/js/api.js`, `auth.js`, `login.js`, `script.js`, `voice.js`, `music.js` — API, autenticação, inicialização, voz e player.
- `frontend/css/style.css`, `frontend/img/circuloIA.png` — apresentação visual.

### Testes encontrados

- `backend/app/pytest/test_ai_integration.py`
- `backend/app/pytest/test_ai_interpretation_schema.py`
- `backend/app/pytest/test_ai_router.py`
- `backend/app/pytest/test_ai_service.py`
- `backend/app/pytest/test_command_validator.py`
- `backend/app/pytest/test_gemini_provider.py`
- `backend/app/pytest/test_parse_conversation.py`
- `backend/app/pytest/test_prompt_builder.py`
- `backend/app/pytest/test_fake.py`
- `backend/app/pytest/test_command_routes.py`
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
