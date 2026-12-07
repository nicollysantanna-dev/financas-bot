# financas-bot

Assistente financeiro pessoal no Telegram. Responde "quanto eu devo, para quem e quando vence?", avisa os vencimentos e guarda um histórico de tudo o que muda, com a opção de desfazer.

> Uso pessoal: o bot só responde ao seu `chat_id`. Mensagens de qualquer outra conta são ignoradas e registradas no log.

## Comandos

| Comando | O que faz |
|---|---|
| `/panorama` | Quanto você deve (só dívidas que terminam), custo fixo mensal, atrasadas e o que vence em 30 dias |
| `/novo` | Cadastra um compromisso passo a passo |
| *(frase livre)* | "financiamento do carro na Caixa, 48x de 890, faltam 30, vence dia 10": a IA monta uma proposta e você confirma, edita ou descarta |
| `/compromissos` | Lista os compromissos para ver, editar ou encerrar |
| `/pagar` | Marca uma conta como paga (também dá para usar o botão "Paguei ✅" do lembrete) |
| `/historico` | Mostra as últimas alterações, cada uma com um botão para desfazer |
| `/cancelar` | Sai do fluxo atual |

Lembretes são enviados todo dia no horário configurado: 3 dias antes do vencimento e no próprio dia.

## Configuração

1. **Bot:** no Telegram, fale com o @BotFather, use `/newbot` e guarde o token.
2. **Seu chat_id:** mande qualquer mensagem para o seu bot e abra `https://api.telegram.org/bot<TOKEN>/getUpdates`. O número em `"chat":{"id": ...}` é o seu `chat_id`.
3. **Chave da API da Anthropic:** crie em console.anthropic.com. A assinatura do app Claude não serve para isso; a API é cobrada por uso, e para uso pessoal o custo é baixo.
4. Copie `.env.exemplo` para `.env` e preencha:

| Variável | Obrigatória | Padrão |
|---|---|---|
| `TELEGRAM_TOKEN` | sim | |
| `TELEGRAM_CHAT_ID` | sim | |
| `ANTHROPIC_API_KEY` | sim | |
| `CAMINHO_BANCO` | não | `data/financas.db` |
| `PASTA_BACKUP` | não | `data/backups` |
| `HORA_LEMBRETE` | não | `09:00` (horário de Brasília) |
| `DIAS_ANTECEDENCIA` | não | `3` |
| `MODELO_IA` | não | `claude-haiku-5-5` |

Nunca faça commit do `.env`; ele já está no `.gitignore`.

## Rodar localmente

```bash
uv sync
```

```bash
uv run --env-file .env python -m financas
```

## Rodar com Docker

```bash
docker build -t financas-bot .
```

```bash
docker run -d --name financas --restart unless-stopped --env-file .env -v "$PWD/data:/app/data" financas-bot
```

O volume `data/` guarda o banco SQLite e os backups.

## Backups

Todo dia, logo depois dos lembretes, o bot copia o banco para `PASTA_BACKUP` e mantém os 14 backups mais recentes. **Esses backups ficam no mesmo servidor que o banco:** se o servidor for perdido, eles vão junto. Copie a pasta para fora periodicamente (outra máquina, um bucket ou um drive).

## Desenvolvimento

```bash
uv run pytest
```

```bash
uv run ruff check
```

O teste de integração com a API real do Claude é opcional e só roda se `ANTHROPIC_API_KEY` estiver definida:

```bash
uv run pytest -m integracao
```

### Arquitetura (hexagonal)

```
src/financas/
  dominio/      regras puras: Dinheiro, Compromisso, Ocorrencia, Panorama, auditoria
  aplicacao/    casos de uso + portas (Protocols): cadastrar, pagar, desfazer, lembretes
  interface/    conversa independente de canal: devolve Resposta(texto, botões)
  adaptadores/  SQLite, Claude, Telegram, relógio
  main.py       composição (o único módulo que conhece todos os adaptadores)
```

Os testes de `tests/contrato` e `tests/aplicacao` rodam contra o repositório em memória e contra o SQLite real, garantindo que os dois se comportam igual.
