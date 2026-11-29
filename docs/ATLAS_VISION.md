# ATLAS - Product Vision

## 1. O que é o ATLAS?

O ATLAS é um projeto de assistente pessoal inteligente que pretende centralizar a interação do usuário com serviços, informações, ferramentas e dispositivos por meio de uma inteligência central.

Seu objetivo é oferecer uma experiência integrada, contextual e consistente, independentemente do dispositivo utilizado.

## 2. Propósito

Construir um assistente capaz de:
- Interpretar solicitações em linguagem natural.
- Executar tarefas.
- Gerenciar informações e lembretes.
- Interagir com serviços externos.
- Manter contexto entre conversas.
- Adaptar o provedor de inteligência artificial conforme a necessidade.
- Operar com diferentes níveis de conectividade.

## 3. Conceito central

O ATLAS não deve ser apenas uma interface de conversa com um modelo de linguagem.

A proposta é construir um sistema que possua:
- Núcleo de inteligência.
- Interpretador.
- Orquestrador.
- Planejador.
- Gerenciador de execução.
- Sistema de memória.
- Roteador de provedores.
- Integrações externas.
- Múltiplas interfaces.

## 4. Portas de entrada

A visão contempla:

- Aplicação web.
- Aplicação mobile.
- Computador.
- Tablet.
- WhatsApp.
- Voz.
- Integração futura com Android Auto.

Todas as interfaces devem consumir os mesmos serviços centrais, respeitando suas capacidades e permissões.

## 5. Inteligência artificial

O ATLAS deverá trabalhar com múltiplos provedores.

Provedores considerados:
- Google Gemini.
- OpenAI.
- Modelos locais, como Ollama.

A escolha do modelo deverá considerar a natureza da tarefa, disponibilidade, custo e conectividade.

O sistema deverá permitir substituição de provedores sem reconstruir toda a aplicação.

## 6. Memória

A visão contempla dois níveis:

### Memória de curto prazo
Contexto da interação atual, informações temporárias e estado das tarefas.

### Memória de longo prazo
Informações relevantes e persistentes que permitam continuidade entre sessões.

A política de armazenamento, recuperação e exclusão deverá ser definida com atenção à privacidade.

## 7. Autonomia controlada

O ATLAS deverá possuir autonomia equilibrada.

Diretriz conceitual:
- Ações de baixo risco: podem ser executadas automaticamente quando autorizadas pelas políticas do sistema.
- Ações de risco moderado: exigem verificações de permissão.
- Ações de alto risco: exigem confirmação explícita.

## 8. Operação online e offline

A arquitetura deverá permitir funcionamento híbrido.

Online:
- Modelos e serviços remotos.
- Integrações externas.
- Sincronização.

Offline:
- Modelos locais.
- Comandos determinísticos.
- Funcionalidades locais disponíveis.
- Acesso limitado a dados e serviços sincronizados.

Não se deve prometer paridade completa entre os modos.

## 9. Infraestrutura e hospedagem

A direção arquitetural considerada é hospedagem em nuvem, mantendo possibilidade de componentes locais.

O sistema deverá considerar:
- Segurança.
- Autenticação.
- Comunicação HTTPS.
- Observabilidade.
- Escalabilidade.
- Persistência.
- Sincronização.

## 10. Estado atual versus visão

A visão descrita neste documento representa o destino desejado do produto.

Não significa que todas essas funcionalidades estejam implementadas no ATLAS0.1.

A implementação atual deve ser consultada no relatório de auditoria e no repositório.