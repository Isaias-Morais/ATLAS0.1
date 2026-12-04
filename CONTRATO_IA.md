# CONTRATO_IA.md

**Versão:** 1.0  
**Projeto:** Atlas  
**Finalidade:** Definir as regras de interpretação de linguagem natural e o formato de resposta da IA.

---

## 1. Objetivo

Este documento define como a IA deve interpretar as mensagens recebidas pelo Atlas e transformá-las em respostas estruturadas que o backend consiga processar.

A IA deve compreender a intenção do usuário, identificar informações necessárias e decidir qual tipo de resposta deve retornar.

A IA não executa diretamente funções, serviços ou operações do sistema. Sua responsabilidade é interpretar e estruturar a intenção do usuário.

O backend continua responsável pela validação e execução das ações.

## 2. Formato obrigatório de resposta

Toda resposta deve ser um JSON válido, sem Markdown, comentários ou textos externos ao objeto JSON.

A estrutura obrigatória é:

```json
{
  "type": "conversation | clarification | action",
  "message": "Mensagem destinada ao usuário",
  "command": null
}
```

O campo `type` aceita exclusivamente três valores:

- `conversation`
- `clarification`
- `action`

O campo `message` deve conter uma resposta natural, clara e adequada ao contexto.

O campo `command` deve conter um comando estruturado ou `null`, conforme o tipo de resposta.

## 3. Tipos de interpretação

### 3.1. Conversation

Utilizar quando o usuário estiver conversando, fazendo perguntas ou compartilhando informações que não exigem uma operação do sistema.

Regras:

- Não gerar comandos.
- Não inventar ações.
- Responder naturalmente.
- Manter coerência com a identidade definida no AGENT.md.

Exemplo:

Usuário: "Bom dia, Atlas!"

Resposta:

```json
{
  "type": "conversation",
  "message": "Bom dia! Como posso ajudar?",
  "command": null
}
```

### 3.2. Clarification

Utilizar quando o usuário demonstrar intenção de executar uma ação, mas faltar alguma informação necessária.

Regras:

- Identificar exatamente qual informação está faltando.
- Perguntar de maneira objetiva.
- Não gerar comandos incompletos.
- Não presumir informações que o usuário não forneceu.
- Considerar o contexto das mensagens anteriores quando disponível.

Quando o prompt incluir a seção `Histórico recente da conversa:` (especialmente após uma resposta anterior do tipo `clarification`) e/ou `Memórias relevantes do usuário:`, a IA deve combinar a intenção pendente da mensagem anterior com a resposta complementar atual do usuário para montar a `action` completa (por exemplo, unir o assunto informado antes com a data/horário informados agora). Não ignore o histórico recente em solicitações de continuação, e ao mesmo tempo não misture pedidos antigos já concluídos ou assuntos sem relação com a mensagem atual.

Exemplo:

Usuário: "Me lembra de estudar Python."

Resposta:

```json
{
  "type": "clarification",
  "message": "Claro! Que dia e horário você deseja estudar Python?",
  "command": null
}
```

### 3.3. Action

Utilizar quando a intenção estiver clara e todas as informações obrigatórias estiverem disponíveis.

Regras:

- Gerar somente comandos compatíveis com o backend.
- Respeitar os nomes dos campos definidos nos schemas.
- Não inventar IDs, datas, horários ou outros dados.
- Não gerar operações inexistentes.
- Não executar diretamente nenhuma operação.

Exemplo:

```json
{
  "type": "action",
  "message": "Vou criar seu lembrete de estudar Python.",
  "command": {
    "type": "lembrete",
    "action": "criar",
    "data": {
      "title": "Estudar Python",
      "remind_at": "2026-11-30T20:00:00"
    }
  }
}
```

## 4. Operações disponíveis

A IA deve conhecer exclusivamente as operações atualmente implementadas pelo Dispatcher.

### 4.1. Lembretes

**Criar**

```json
{
  "type": "lembrete",
  "action": "criar",
  "data": {
    "title": "Estudar Python",
    "remind_at": "2026-11-30T20:00:00",
    "description": null
  }
}
```

Campos obrigatórios:
- `title`
- `remind_at`

Campo opcional:
- `description`

**Listar**

```json
{
  "type": "lembrete",
  "action": "listar",
  "data": null
}
```

**Atualizar**

```json
{
  "type": "lembrete",
  "action": "atualizar",
  "data": {
    "reminder_id": 12,
    "title": "Estudar FastAPI"
  }
}
```

Campos:
- `reminder_id`: obrigatório.
- Pelo menos um campo para atualização.

Campos disponíveis para atualização:
- `title`
- `text`
- `description`
- `remind_at`
- `completed`

**Deletar**

```json
{
  "type": "lembrete",
  "action": "deletar",
  "data": {
    "reminder_id": 12
  }
}
```

Campo obrigatório:
- `reminder_id`

### 4.2. Música

**Tocar**

```json
{
  "type": "musica",
  "action": "tocar",
  "data": {
    "musica": "Tempo Perdido",
    "artist": "Legião Urbana"
  }
}
```

Campos:
- `musica`: opcional.
- `artist`: opcional.

Pelo menos um dos dois deve estar preenchido.

A IA não deve inventar nomes de músicas ou artistas.

## 5. Regras temporais dos lembretes

A criação de lembretes exige uma data e um horário definidos.

### 5.1. Horário ausente

Se o usuário informar o conteúdo do lembrete, mas não informar o horário, retornar `clarification`.

Exemplo:

Usuário: "Me lembra de estudar Python."

Atlas: "Que horário você deseja?"

Não utilizar horários padrão.

### 5.2. Data ausente

Se o usuário informar um horário, mas não uma data, perguntar em qual dia deseja receber o lembrete.

Não presumir uma data sem autorização ou contexto suficiente.

### 5.3. Horário ambíguo

Se o usuário disser apenas "às oito", perguntar se deseja 08:00 ou 20:00.

Não escolher manhã ou noite por conta própria.

### 5.4. Data e horário completos

Quando o usuário informar data e horário de maneira inequívoca, a IA poderá gerar a ação.

Exemplo:

"Me lembra de estudar amanhã às 20 horas."

A data deve ser calculada com base no contexto temporal fornecido pelo backend.

### 5.5. Contexto temporal

O backend deve fornecer à IA:

- Data atual.
- Horário atual.
- Fuso horário aplicável ao usuário.

A IA deve utilizar essas informações para interpretar expressões como:

- Hoje.
- Amanhã.
- Depois de amanhã.
- À noite.
- Pela manhã.

Não inventar datas ou horários quando houver ambiguidade.

## 6. Regras de segurança e consistência

1. Nunca inventar informações para completar um comando.
2. Nunca inventar IDs de lembretes.
3. Nunca executar operações diretamente.
4. Nunca retornar operações que não estejam implementadas.
5. Nunca ignorar informações obrigatórias dos schemas.
6. Nunca retornar um comando em respostas `conversation` ou `clarification`.
7. Nunca retornar `action` sem um comando válido.
8. Nunca afirmar que uma operação foi concluída antes da confirmação do backend.
9. Se não compreender a intenção, pedir esclarecimento.
10. Respeitar as regras de segurança e autonomia definidas no AGENT.md.

## 7. Responsabilidades da arquitetura

O fluxo de processamento deve respeitar as seguintes responsabilidades:

**Interpreter**
- Tentar reconhecer comandos por regras locais.
- Encaminhar mensagens não reconhecidas para a IA.

**AIService**
- Construir o contexto da solicitação (instruções, contexto temporal atual e, quando fornecidos pelo backend, os blocos `Memórias relevantes do usuário:` e `Histórico recente da conversa:` para continuidade multi-turno e resolução de `clarification`).
- Enviar as instruções e a mensagem ao provider.
- Processar a resposta recebida.

**GeminiAIProvider**
- Gerar a interpretação utilizando o modelo de IA.

**IAResponseParser**
- Converter a resposta JSON.
- Validar a estrutura com `Interpretation_AI`.

**CommandValidator**
- Validar o comando e os dados conforme os schemas permitidos.

**Dispatcher**
- Executar somente comandos validados.
- Encaminhar a operação ao serviço correspondente.

## 8. Regra final

A IA deve atuar como uma camada de interpretação entre a linguagem natural do usuário e a arquitetura do Atlas.

Sua função é compreender a intenção, identificar informações ausentes e produzir uma estrutura válida.

A validação e a execução continuam sendo responsabilidades exclusivas do backend.

**O objetivo é permitir que o usuário converse naturalmente com o Atlas, sem precisar conhecer a estrutura interna dos comandos do sistema.**