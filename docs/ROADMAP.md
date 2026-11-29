# ATLAS - Development Roadmap

## Estratégia geral

O desenvolvimento será dividido em duas linhas:

1. Estabilização e evolução do ATLAS0.1.
2. Projeto e implementação progressiva da arquitetura futura.

Não haverá reescrita automática do sistema.

## Fase 1 - Conhecimento e documentação

Estado: EM PREPARAÇÃO.

- [ ] Auditoria técnica.
- [ ] Documentação da arquitetura atual.
- [ ] Documentação da visão futura.
- [ ] Registro das decisões arquiteturais.
- [ ] Manual permanente dos agentes.
- [ ] Histórico do projeto.

## Fase 2 - Estabilização do ATLAS0.1

Estado: PLANEJADO.

- [ ] Validar inicialização e configurações.
- [ ] Revisar autenticação e autorização.
- [ ] Organizar configurações ambientais.
- [ ] Avaliar estratégia de migrações.
- [ ] Revisar fluxo de comandos.
- [ ] Verificar integração entre IA e API.
- [ ] Completar testes de integração.
- [ ] Melhorar retorno do frontend.
- [ ] Revisar tratamento de erros.

## Fase 3 - Definição da arquitetura futura

Estado: PLANEJADO.

- [ ] Especificar API Gateway.
- [ ] Definir Atlas Orchestrator.
- [ ] Definir contratos de Interpreter e Planner.
- [ ] Especificar Execution Manager.
- [ ] Definir Memory Manager.
- [ ] Definir AI Provider Router.
- [ ] Definir Tool Manager.
- [ ] Definir políticas de autorização.
- [ ] Definir comunicação entre interfaces.

## Fase 4 - Núcleo inteligente

Estado: PLANEJADO.

- [ ] Evoluir interpretação de comandos.
- [ ] Implementar contexto central.
- [ ] Implementar orquestração.
- [ ] Criar planejamento de tarefas.
- [ ] Integrar múltiplos provedores.
- [ ] Criar fallback de provedores.
- [ ] Implementar execução controlada.
- [ ] Criar observabilidade.

## Fase 5 - Memória

Estado: PLANEJADO.

- [ ] Definir estrutura de memória de trabalho.
- [ ] Definir memória de longo prazo.
- [ ] Avaliar pgvector.
- [ ] Implementar recuperação contextual.
- [ ] Definir políticas de retenção.
- [ ] Implementar controle de privacidade.

## Fase 6 - Interfaces

Estado: PLANEJADO.

- [ ] Evoluir PWA.
- [ ] Desenvolver interface mobile.
- [ ] Desenvolver interface desktop.
- [ ] Integrar WhatsApp.
- [ ] Integrar tablet.
- [ ] Avaliar Android Auto.

## Fase 7 - Integrações e automações

Estado: PLANEJADO.

- [ ] Calendário.
- [ ] E-mail.
- [ ] Música.
- [ ] Lembretes.
- [ ] Serviços externos.
- [ ] Automações.
- [ ] Execução de tarefas em segundo plano.

## Fase 8 - Infraestrutura e operação

Estado: PLANEJADO.

- [ ] Docker.
- [ ] Hospedagem em nuvem.
- [ ] Segurança de comunicação.
- [ ] Monitoramento.
- [ ] Logs estruturados.
- [ ] Backup e recuperação.
- [ ] Sincronização entre dispositivos.
- [ ] Estratégia de operação offline.

## Critérios de avanço

Uma fase não deve ser considerada concluída apenas porque seus arquivos foram criados.

Cada entrega deve possuir:
- Requisitos definidos.
- Implementação revisada.
- Testes adequados.
- Documentação.
- Critérios de aceitação.
- Aprovação do responsável pelo projeto.

## Regra de prioridade

Estabilizar o que já existe, definir os contratos da arquitetura futura e evoluir progressivamente.

Não implementar funcionalidades futuras antes de compreender suas dependências.