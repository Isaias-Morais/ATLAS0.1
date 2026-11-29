# ATLAS - Project History

## 1. Objetivo deste documento

Registrar a evolução do projeto, as decisões discutidas e as mudanças de direção.

Este documento deve diferenciar acontecimentos confirmados, decisões aceitas e ideias futuras.

## 2. Origem e evolução técnica

O ATLAS0.1 foi desenvolvido com foco em um assistente pessoal utilizando Python e uma interface web.

A implementação evoluiu para incluir:
- FastAPI.
- SQLAlchemy.
- PostgreSQL.
- Autenticação JWT.
- Usuários e lembretes.
- Interpretador de comandos.
- Dispatcher.
- Integração com YouTube.
- Interface web com voz.
- Estrutura inicial de provedores de IA.

## 3. Evolução da inteligência artificial

Foi definida uma direção de arquitetura que permite utilizar múltiplos provedores.

O projeto passou a considerar:
- Interface base de provedores.
- Gemini.
- FakeAI.
- AIService.
- AIRouter.
- Parser de respostas estruturadas.

A intenção é evitar dependência estrutural de um único fornecedor.

## 4. Decisões de novembro de 2026

### 21/11/2026 - Direção arquitetural

Foram aceitas as seguintes diretrizes:
- Autonomia equilibrada.
- Memória de curto e longo prazo.
- Suporte a múltiplos provedores de IA.
- Hospedagem em nuvem.

Também foram discutidos:
- Pydantic AI.
- PostgreSQL com pgvector.
- Docker.
- WebSocket.
- LangGraph para workflows mais complexos.

Foi estabelecida a intenção de preservar o fluxo de comandos existente e evoluí-lo com Orchestrator, contexto, planejamento e execução.

### 28/11/2026 - Visão multiplataforma

A visão foi ampliada para contemplar diferentes portas de entrada:
- WhatsApp.
- Celular.
- Web.
- Computador.
- Tablet.
- Android Auto.

Foi reforçada a ideia de um núcleo central compartilhado, responsável pela inteligência e execução.

O tablet foi considerado uma possível interface física para o Atlas, enquanto o computador poderia fornecer capacidade de processamento.

### 29/11/2026 - Auditoria técnica

Foi realizada uma inspeção estática do repositório ATLAS0.1.

Principais conclusões:
- Backend FastAPI identificado.
- Frontend HTML, CSS e JavaScript identificado.
- SQLAlchemy e modelos de usuário e lembrete identificados.
- Estrutura inicial de IA identificada.
- Integração completa da IA ao fluxo de comandos não confirmada.
- Memória persistente não identificada.
- Migrações não identificadas.
- Funcionalidades multiplataforma ainda planejadas.

Nenhum teste, migração ou implementação foi executado durante a auditoria.

### 29/11/2026 - Estratégia de documentação

Foi decidido:
- Preparar um pacote completo de contexto.
- Criar um manual permanente para agentes.
- Preservar a arquitetura atual.
- Projetar separadamente a arquitetura futura.
- Não modificar o código durante a preparação documental.

## 5. Histórico de ferramentas de desenvolvimento

O projeto utiliza PyCharm, Git e ferramentas do ecossistema Python.

Codex foi introduzido como agente para inspeção e desenvolvimento assistido.

OpenCode foi selecionado como futuro agente de programação com suporte a diferentes provedores de modelos.

A intenção é compartilhar documentação e regras de trabalho entre os agentes.

## 6. Princípio de continuidade

Decisões futuras deverão ser registradas neste documento ou em documentos de decisões arquiteturais.

O histórico não deve transformar ideias antigas em requisitos obrigatórios.

Quando uma decisão for substituída, registrar:
- Decisão anterior.
- Nova decisão.
- Motivo da mudança.
- Data.
- Impactos.