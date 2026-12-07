# Assistente financeiro pessoal no Telegram — Design

Data: 2026-12-07 · Status: aprovado

## 1. Intenção e porquê

A dona do projeto chegou a um ponto em que **não sabe mais quanto deve, para quem e quando vence**. Usa 3 bancos. Quer um assistente pessoal (uso exclusivo dela) no Telegram que:

1. devolva o panorama das dívidas e contas a pagar;
2. lembre dos vencimentos antes que passem;
3. encontre e separe as assinaturas recorrentes;
4. registre gastos do dia a dia por mensagem em linguagem natural;
5. depois, gere relatórios e dicas de economia.

O Claude (via API da Anthropic) é o "cérebro" para interpretar mensagens e documentos. O projeto também serve de estudo de arquitetura hexagonal; o código deve refletir isso.

**Sucesso:** em poucas semanas de uso, ela consegue perguntar "quanto eu devo?" e receber uma resposta confiável, e não perde mais vencimentos.

## 2. Objetivos, não-objetivos e antiobjetivos

**Objetivos (em ordem de entrega)**
- **Fase 1 — Panorama de dívidas e contas:** cadastro de compromissos (fatura de cartão, parcelamento, empréstimo, conta fixa) com valor, vencimento, parcelas restantes e saldo devedor. Comando que resume tudo.
- **Fase 2 — Lembretes:** aviso automático N dias antes do vencimento e no dia; marcar como pago pelo próprio chat.
- **Fase 3 — Importação de extratos/faturas:** enviar arquivo pelo Telegram (CSV, OFX ou PDF de fatura); o sistema extrai transações e propõe atualizações nas dívidas.
- **Fase 4 — Assinaturas:** detectar cobranças recorrentes nas transações importadas e listá-las separadas, com custo mensal e anual total.
- **Fase 5 — Gastos por mensagem:** "gastei 40 no mercado" → transação categorizada.
- **Fase 6 — Relatórios e dicas:** resumo mensal por categoria, evolução da dívida, sugestões de economia.

**Não-objetivos (por enquanto)**
- Integração automática com bancos via Open Finance (Pluggy). Fica para depois, mas o design **deve** permitir plugar sem mexer no domínio.
- WhatsApp. Multiusuário. Interface web.
- Pagar contas ou movimentar dinheiro. O sistema só lê e registra.

**Antiobjetivos (seria um fracasso mesmo funcionando)**
- O bot registrar ou alterar dívidas com base numa interpretação da IA **sem confirmação** dela — um número errado destrói a confiança no panorama, que é o motivo do projeto.
- Qualquer pessoa além dela conseguir falar com o bot ou ver os dados.
- Depender de um passo manual chato e frequente a ponto de ela abandonar o uso (meta: importação no máximo uma vez por mês por banco).

## 3. Restrições

- **Linguagem:** Python 3.12+.
- **Canal:** Telegram Bot API, biblioteca `python-telegram-bot` (v21+, async).
- **Persistência:** SQLite (arquivo único), com migrações versionadas.
- **Agendamento:** APScheduler (ou o `JobQueue` do python-telegram-bot, que usa APScheduler) no mesmo processo.
- **IA:** API da Anthropic com chave própria (a assinatura do app Claude não serve para isso). Modelo pequeno (Haiku) para interpretar frases e extrair dados de faturas; modelo maior (Sonnet) só para relatórios e dicas.
- **Hospedagem:** um processo rodando em servidor pequeno (VPS ou plano gratuito equivalente). Long polling, sem necessidade de domínio/HTTPS.
- **Segurança:** o bot só processa mensagens do `chat_id` configurado; o resto é ignorado silenciosamente e logado. Segredos (token do bot, chave da Anthropic) em variáveis de ambiente, nunca no repositório. Backup diário do arquivo SQLite.
- **Custos:** baixos (ordem de poucos reais/mês de API + servidor).
- **Testes:** tudo testado (pytest). Domínio testado sem I/O; adaptadores com testes próprios; casos de uso testados com fakes das portas.
- **Moeda:** BRL. Valores monetários em centavos (`int`) ou `Decimal` — nunca `float`.
- **Fuso:** America/Sao_Paulo para vencimentos e lembretes.

## 4. Abordagens consideradas

| Abordagem | Trade-off | Decisão |
|---|---|---|
| **Fonte de dados** — A: agregador Open Finance (Pluggy) | Automático, mas pago e burocrático | Futuro |
| B: importação de extrato/fatura pelo Telegram | Grátis, funciona com qualquer banco, exige ação mensal | |
| **C: B agora, A depois, atrás de uma porta** | Resultado rápido sem fechar a porta | **Escolhida** |
| **Plataforma** — 1: bot Python + SQLite em servidor pequeno | Stack dela, domínio isolado e testável; exige cuidar do servidor | **Escolhida** |
| 2: serverless (Cloudflare Workers + D1) | Sem servidor, mas TypeScript e limites para processar PDF | Descartada |
| 3: Google Sheets como banco | Visível/editável, mas frágil como fonte de verdade | Descartada (pode virar adaptador de exportação) |
| **Canal** — WhatsApp | Templates pagos para mensagens proativas; libs não oficiais arriscam banimento | Descartado |
| **Telegram** | Gratuito, API simples, mensagens proativas livres | **Escolhido** |

## 5. Arquitetura (escolhida pelo assistente; plataforma escolhida por ela)

Arquitetura hexagonal (portas e adaptadores):

```
            ┌──────────────── adaptadores de entrada ────────────────┐
Telegram ──►│ handlers de comandos/mensagens/arquivos · agendador    │
            └───────────────┬────────────────────────────────────────┘
                            ▼
                   casos de uso (aplicação)
                            ▼
                     domínio (Python puro)
                            ▲
            ┌───────────────┴──── portas de saída ───────────────────┐
            │ RepositorioCompromissos · RepositorioTransacoes        │
            │ FonteDeTransacoes · InterpretadorIA · Notificador      │
            │ Relogio                                                │
            └───────────────┬────────────────────────────────────────┘
                            ▼
   adaptadores de saída: SQLite · ImportadorCSV/OFX/PDF · ClaudeAPI
                         · TelegramNotificador · RelogioSistema
                         (futuro: AdaptadorPluggy, ExportadorSheets)
```

Regras:
- O domínio não importa nada de Telegram, SQLite ou Anthropic.
- Casos de uso dependem apenas de portas (protocolos/ABCs).
- A composição (injeção das dependências) fica num único ponto de entrada.
- `Relogio` é uma porta para os lembretes serem testáveis sem esperar o tempo passar.

### Conceitos do domínio (núcleo)
- **Compromisso:** algo que ela deve pagar. Tipos: fatura de cartão, parcelamento, empréstimo, conta fixa, assinatura. Atributos: descrição, credor/banco, valor da parcela, dia ou data de vencimento, parcelas totais e restantes (quando houver), status.
- **Ocorrência de vencimento:** uma instância concreta a pagar (ex.: fatura de janeiro), com valor, data e status (pendente, paga, atrasada).
- **Transação:** movimentação vinda de importação ou de mensagem (data, valor, descrição, categoria, conta/banco, origem).
- **Assinatura:** compromisso recorrente detectado a partir das transações (mesmo estabelecimento, valor parecido, periodicidade ~mensal/anual).
- **Panorama:** visão calculada: total devido, próximo vencimento, o que vence nos próximos 30 dias, saldo devedor total por credor, atrasados.

### Fluxo com IA: sempre propor, nunca gravar direto
Toda saída do Claude (frase interpretada, transações extraídas de PDF, assinatura detectada, sugestão de atualização de dívida) vira uma **proposta** mostrada no chat com botões (confirmar / editar / descartar). Só a confirmação grava. A IA deve devolver JSON estruturado (tool use / saída estruturada), validado antes de virar proposta.

## 6. Comportamento esperado por fase

**Fase 1 — Panorama**
- Cadastro guiado de compromisso (conversa passo a passo no Telegram) e também por frase livre ("financiamento do carro, 48x de 890, faltam 30, vence dia 10") via IA + confirmação.
- `/panorama`: total devido, atrasados em destaque, próximos 30 dias, saldo por credor.
- Listar, editar e encerrar compromissos.

**Fase 2 — Lembretes**
- Job diário (horário configurável, padrão 9h) que avisa vencimentos em 3 dias (padrão configurável) e no dia.
- Botão "paguei" na mensagem de lembrete marca a ocorrência como paga e, se for parcelamento, decrementa as parcelas restantes.
- Ocorrências não pagas após o vencimento viram "atrasadas" e aparecem no panorama.

**Fase 3 — Importação**
- Ela envia o arquivo; o sistema identifica o formato (CSV, OFX, PDF de fatura).
- CSV/OFX: parsing determinístico. PDF: extração de texto + IA para estruturar.
- Deduplicação de transações já importadas (mesma conta, data, valor, descrição).
- Ao importar uma fatura, propõe atualizar o valor da ocorrência correspondente da fatura do cartão.

**Fase 4 — Assinaturas**
- Detecção por heurística (mesmo estabelecimento normalizado, valores dentro de uma tolerância, intervalo ~30 ou ~365 dias, ao menos 2 ocorrências) com IA opcional para normalizar nomes ("NETFLIX.COM*123" → Netflix).
- `/assinaturas`: lista com custo mensal, custo anual e total. Ela pode marcar "cancelar" (vira lembrete pessoal) ou "manter".

**Fase 5 — Gastos por mensagem**
- Mensagem livre ("gastei 40 no mercado", "uber 23,50 ontem") → proposta de transação categorizada → confirmação.
- Categorias padrão fixas no início (mercado, transporte, alimentação fora, moradia, saúde, lazer, assinaturas, outros), editáveis depois.

**Fase 6 — Relatórios e dicas**
- `/relatorio [mês]`: gastos por categoria, comparação com mês anterior, evolução do saldo devedor.
- Resumo mensal automático no dia 1.
- Dicas geradas pelo modelo maior a partir de dados agregados (não das transações cruas uma a uma), sempre com números concretos ("assinaturas somam R$ X/mês, Y% da renda" etc.).

## 7. Deixado para quem for construir

- Estrutura exata de pastas, nomes de módulos e de tabelas.
- Biblioteca de migração (ex.: Alembic com SQLAlchemy Core, ou migrações SQL simples) e se usa ORM.
- Bibliotecas de parsing (OFX, PDF).
- Formato exato das mensagens e teclados do Telegram, desde que curtos e legíveis no celular.
- Escolha concreta do servidor e da forma de deploy (Docker é bem-vindo), e do destino do backup.
- Prompts do Claude e esquemas JSON de saída.
- Gerenciador de dependências (uv/poetry/pip).

## 8. Decisões tomadas pelo assistente na revisão (sujeitas à aprovação)

- **Conta é entidade de primeira classe** (banco + tipo: corrente ou cartão). Ao enviar um arquivo, se o formato não identificar a conta (CSV/PDF), o bot pergunta qual é com botões.
- **Cartão de crédito:** compras parceladas no cartão e assinaturas cobradas no cartão **não** viram compromissos separados com cobrança própria; elas compõem a fatura. No panorama aparecem como detalhe do cartão ("parcelas futuras já comprometidas"). Isso evita contar o mesmo dinheiro duas vezes.
- **Ocorrências de valor variável** (fatura antes da importação, contas de consumo): valor estimado = último valor conhecido, marcado como "estimado" na mensagem e no panorama; vira "confirmado" quando a fatura é importada ou ela edita. Ocorrências geradas com 3 meses de antecedência.
- **Conciliação na importação** (sempre como proposta, nunca automática):
  - pagamento de fatura/conta encontrado no extrato → propõe marcar a ocorrência como paga;
  - gasto registrado por mensagem que bate com transação importada (mesma conta ou sem conta, valor igual, data ±3 dias) → propõe unir os dois registros;
  - pagamento de fatura no extrato da conta corrente é classificado como "pagamento de fatura" e não entra nos relatórios de gastos (os gastos vêm das compras do cartão).
- **Deduplicação:** usa o ID da transação quando o formato fornece (OFX). Sem ID, usa conta + data + valor + descrição + posição na lista do arquivo, para não descartar compras idênticas legítimas no mesmo dia.

## 9. Decisões dela após a revisão

- **"Quanto eu devo" = só dívidas com fim** (empréstimos, financiamentos, parcelamentos, fatura atual do cartão). Contas fixas e assinaturas aparecem em outro número: **custo fixo mensal**. O panorama mostra os dois separados, nunca somados.
- **Empréstimos e financiamentos guardam dois valores:** saldo nominal (parcelas restantes × parcela, calculado) e **saldo de quitação** (informado por ela, com data da última atualização). O panorama mostra a diferença ("economia se quitar hoje"). Se o saldo de quitação estiver desatualizado há mais de 60 dias, o bot sugere atualizar.
- **Bancos:** Nubank, Itaú e Caixa. A Fase 3 começa por esses três; os formatos exatos (CSV/OFX/PDF de cada um) serão confirmados com arquivos reais anonimizados, que viram fixtures de teste. Preferir OFX quando o banco oferece; CSV/PDF como complemento.
- **`/historico` desde a Fase 1:** toda alteração de dados (criar, editar, pagar, importar, unir registros) vira um registro de auditoria imutável com o estado anterior e o novo, a origem (comando manual, proposta da IA, importação, lembrete) e o horário. `/historico` lista as últimas alterações com botão "desfazer"; desfazer é ele próprio uma nova alteração registrada (nunca apaga histórico). Uma importação inteira pode ser desfeita de uma vez.
- **Renda:** valor mensal configurado (líquido). Ela pode informá-lo digitando ou enviando o holerite ao bot, que extrai o valor líquido via IA e pede confirmação. O holerite não é armazenado depois da extração, apenas o valor e o mês de referência.
