# MVP — Panorama, Lembretes e Histórico: Plano de Implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Um bot de Telegram, só da dona, que responde "quanto eu devo?" (Fase 1), avisa vencimentos e registra pagamentos (Fase 2) e permite ver/desfazer qualquer alteração (`/historico`).

**Escopo deste plano:** Fases 1 e 2 do design + `/historico`. As Fases 3 a 6 (importação, assinaturas, gastos por mensagem, relatórios) terão planos próprios, construídos sobre as portas definidas aqui.

**Architecture:** Hexagonal. `dominio/` é Python puro (sem I/O). `aplicacao/` contém casos de uso que dependem só de portas (`Protocol`). `interface/` traduz conversa em chamadas de caso de uso e devolve `Resposta` (texto + botões), sem conhecer o Telegram. `adaptadores/` implementa portas e entradas: SQLite, Claude, Telegram. A composição fica em `main.py`.

**Tech Stack:** Python 3.12+, uv, pytest, ruff, `python-telegram-bot[job-queue]>=21`, `anthropic`, SQLite (`sqlite3` da stdlib).

**Spec:** `docs/superpowers/specs/2026-12-07-assistente-financeiro-telegram-design.md`

## Global Constraints

- Python 3.12+; dependências gerenciadas com `uv` (`uv add`, `uv run pytest`).
- Dinheiro sempre em centavos (`int`) dentro do tipo `Dinheiro`; nunca `float`.
- Fuso fixo `America/Sao_Paulo` para tudo que envolve "hoje" e horário de lembrete; datas obtidas só via porta `Relogio`.
- O domínio não importa nada de `telegram`, `anthropic` ou `sqlite3`. `aplicacao/` não importa adaptadores.
- Toda saída da IA vira **proposta** com botões; só a confirmação grava.
- Toda alteração de dados de compromisso/ocorrência gera `RegistroAuditoria` na mesma transação.
- "Total devido" e "custo fixo mensal" nunca são somados.
- O bot só processa updates do `chat_id` configurado; o resto é ignorado e logado (nível WARNING), sem resposta.
- Segredos só por variável de ambiente; `.env` no `.gitignore`.
- Mensagens em texto puro (sem `parse_mode`), em português.
- `callback_data` dos botões ≤ 64 bytes.
- Modelo da IA para interpretação: `claude-haiku-5-5` (configurável).
- Saldo de quitação considerado desatualizado após 60 dias.
- Lembretes: padrão 09:00, 3 dias de antecedência e no dia; ocorrências geradas 3 meses à frente.

## Review Focus

1. **Dia de vencimento 29–31 em mês curto** → vence no último dia do mês (28/02, 30/04), nunca erro nem pulo de mês. Teste na Task 2.
2. **Valores digitados no jeito brasileiro** ("1.240,50", "R$ 40", "40,5", "1.240") são entendidos corretamente; "0", "-5", "abc" são recusados com mensagem. Teste na Task 1.
3. **Botão "Paguei" clicado duas vezes (ou lembrete antigo)** → responde "já estava paga" e não decrementa parcela de novo. Teste na Task 7.
4. **Desfazer uma alteração que foi modificada depois** → recusa explicando o motivo, sem sobrescrever o estado atual. Teste na Task 8.
5. **IA fora do ar, resposta incompleta ou inválida** → mensagem amigável sugerindo `/novo`, nada gravado. Testes nas Tasks 10 e 12.

---

## Estrutura de arquivos

```
pyproject.toml  .gitignore  .env.exemplo  Dockerfile  README.md
src/financas/
  __main__.py                 # python -m financas → main()
  main.py                     # composição das dependências
  config.py                   # Config.de_ambiente
  dominio/
    erros.py                  # exceções de domínio
    dinheiro.py               # Dinheiro
    ids.py                    # novo_id()
    vencimentos.py            # data_vencimento, proximos_vencimentos
    compromisso.py            # TipoCompromisso, Compromisso
    ocorrencia.py             # StatusOcorrencia, Ocorrencia
    panorama.py               # Panorama, calcular_panorama
    auditoria.py              # Origem, Entidade, RegistroAuditoria
    serializacao.py           # dict <-> entidades (para auditoria)
  aplicacao/
    portas.py                 # Protocols: Relogio, repositórios, UoW, InterpretadorIA
    erros.py                  # exceções de aplicação
    propostas.py              # PropostaCompromisso, CAMPOS_EDITAVEIS, converter_campo
    auditar.py                # registrar_alteracao
    ocorrencias.py            # sincronizar_ocorrencias
    compromissos.py           # ServicoCompromissos
    historico.py              # ServicoHistorico
    consultas.py              # ServicoConsultas
    lembretes.py              # Lembrete, ServicoLembretes
  interface/
    respostas.py              # Botao, Resposta
    formatacao.py             # textos das mensagens
    fluxo_cadastro.py         # FluxoCadastro (máquina de estados)
    controlador.py            # ControladorBot
  adaptadores/
    relogio.py                # RelogioSistema
    sqlite/
      migracoes/001_inicial.sql
      conexao.py              # abrir_conexao, aplicar_migracoes
      unidade_de_trabalho.py  # UnidadeDeTrabalhoSQLite + repositórios
      backup.py               # fazer_backup
    claude/interpretador.py   # InterpretadorClaude
    telegram/bot.py           # construir_aplicacao, para_teclado
tests/
  fakes.py                    # RelogioFixo, UnidadeDeTrabalhoMemoria, InterpretadorFake
  construtores.py             # um_compromisso(...), uma_ocorrencia(...) para testes
  dominio/ aplicacao/ interface/ adaptadores/ contrato/
```

---

### Task 1: Projeto base e `Dinheiro`

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `.env.exemplo`, `src/financas/__init__.py`, `src/financas/dominio/__init__.py`, `src/financas/dominio/erros.py`, `src/financas/dominio/dinheiro.py`, `src/financas/dominio/ids.py`
- Test: `tests/dominio/test_dinheiro.py`

**Interfaces:**
- Produces:
  - `class ErroDeDominio(Exception)`; `class ValorInvalido(ErroDeDominio, ValueError)`; `class CompromissoInvalido(ErroDeDominio, ValueError)`; `class OcorrenciaJaPaga(ErroDeDominio)`; `class OcorrenciaCancelada(ErroDeDominio)` — em `dominio/erros.py`. Toda exceção de domínio carrega mensagem em português pronta para o usuário.
  - `@dataclass(frozen=True, order=True) class Dinheiro: centavos: int` com `de_texto(texto: str) -> Dinheiro` (classmethod), `zero() -> Dinheiro` (classmethod), `__add__`, `__sub__`, `__mul__(int)`, `formatar() -> str`.
  - `novo_id() -> str` → `uuid4().hex` (32 caracteres).

- [ ] **Step 1: Criar o projeto**

`uv init --package --name financas .` (ou criar `pyproject.toml` à mão com layout `src/`), `uv add "python-telegram-bot[job-queue]>=21" anthropic`, `uv add --dev pytest ruff`. Em `pyproject.toml`: `[tool.pytest.ini_options] testpaths=["tests"]`, `pythonpath=["src"]`, `markers=["integracao: chama serviços externos reais"]`, `addopts="-m 'not integracao'"`. `.gitignore`: `.venv/`, `__pycache__/`, `.env`, `data/`. `.env.exemplo` com as chaves da Task 14 sem valores.

- [ ] **Step 2: Escrever os testes que falham**

```python
@pytest.mark.parametrize("texto,centavos", [
    ("1.240,50", 124050), ("R$ 40", 4000), ("r$40,00", 4000), ("40,5", 4050),
    ("23.50", 2350), ("1.240", 124000), ("1240", 124000), (" 7,99 ", 799),
])
def test_de_texto_aceita_formatos_brasileiros(texto, centavos):
    assert Dinheiro.de_texto(texto) == Dinheiro(centavos)

@pytest.mark.parametrize("texto", ["", "abc", "0", "0,00", "-5", "1,2,3", "12,345"])
def test_de_texto_recusa_invalidos(texto):
    with pytest.raises(ValorInvalido):
        Dinheiro.de_texto(texto)

@pytest.mark.parametrize("centavos,esperado", [
    (124050, "R$ 1.240,50"), (5, "R$ 0,05"), (123456789, "R$ 1.234.567,89"),
    (0, "R$ 0,00"), (-1000, "-R$ 10,00"),
])
def test_formatar(centavos, esperado):
    assert Dinheiro(centavos).formatar() == esperado

def test_aritmetica():
    assert Dinheiro(100) + Dinheiro(50) == Dinheiro(150)
    assert Dinheiro(100) - Dinheiro(150) == Dinheiro(-50)
    assert Dinheiro(890) * 30 == Dinheiro(26700)
    assert sum([Dinheiro(1), Dinheiro(2)], Dinheiro.zero()) == Dinheiro(3)
```

- [ ] **Step 3: Rodar e ver falhar**

Run: `uv run pytest tests/dominio/test_dinheiro.py -v` — Expected: FAIL (ImportError).

- [ ] **Step 4: Implementar `Dinheiro` em `dominio/dinheiro.py`**

Regra de parsing: remover `R$`/`r$` e espaços; se houver `,` → é o separador decimal (no máximo uma, com 1 ou 2 dígitos depois) e `.` são milhares; sem `,` → `.` seguido de exatamente 2 dígitos no fim é decimal, senão `.` é milhar. Usar `Decimal` no parsing. Resultado precisa ser > 0, senão `ValorInvalido("Valor inválido: '<texto>'. Exemplos: 40, 40,50, 1.240,50")`.

- [ ] **Step 5: Rodar e ver passar** — `uv run pytest -v && uv run ruff check` → tudo verde.

- [ ] **Step 6: Commit** — `git add -A && git commit -m "feat: projeto base e tipo Dinheiro"`

---

### Task 2: Vencimentos, `Compromisso` e `Ocorrencia`

**Files:**
- Create: `src/financas/dominio/vencimentos.py`, `src/financas/dominio/compromisso.py`, `src/financas/dominio/ocorrencia.py`, `tests/construtores.py`
- Test: `tests/dominio/test_vencimentos.py`, `tests/dominio/test_compromisso.py`, `tests/dominio/test_ocorrencia.py`

**Interfaces:**
- Consumes: `Dinheiro`, erros (Task 1).
- Produces:
  - `data_vencimento(ano: int, mes: int, dia: int) -> date` (dia limitado ao último dia do mês).
  - `proximos_vencimentos(dia: int, hoje: date, meses: int) -> list[date]` — exatamente `meses` datas consecutivas mensais; a primeira é a deste mês se `>= hoje`, senão a do mês seguinte.
  - `class TipoCompromisso(StrEnum)`: `CARTAO="cartao"`, `PARCELAMENTO="parcelamento"`, `EMPRESTIMO="emprestimo"`, `CONTA_FIXA="conta_fixa"`, `ASSINATURA="assinatura"`; propriedades `e_divida` (CARTAO, PARCELAMENTO, EMPRESTIMO), `e_parcelado` (PARCELAMENTO, EMPRESTIMO), `valor_variavel` (CARTAO, CONTA_FIXA), `rotulo` (texto em português: "Cartão de crédito", "Parcelamento", "Empréstimo/financiamento", "Conta fixa", "Assinatura").
  - `@dataclass class Compromisso`: `id: str`, `descricao: str`, `credor: str`, `tipo: TipoCompromisso`, `valor_parcela: Dinheiro`, `dia_vencimento: int`, `parcelas_total: int | None = None`, `parcelas_restantes: int | None = None`, `saldo_quitacao: Dinheiro | None = None`, `saldo_quitacao_em: date | None = None`, `ativo: bool = True`. Métodos: `validar() -> None` (chamado em `__post_init__`; levanta `CompromissoInvalido`), `saldo_nominal() -> Dinheiro | None`, `economia_quitacao() -> Dinheiro | None`, `quitacao_desatualizada(hoje: date, limite_dias: int = 60) -> bool`, `registrar_parcela_paga() -> None`.
  - `class StatusOcorrencia(StrEnum)`: `PENDENTE`, `PAGA`, `CANCELADA` (valores minúsculos).
  - `@dataclass class Ocorrencia`: `id: str`, `compromisso_id: str`, `vencimento: date`, `valor: Dinheiro`, `estimado: bool`, `status: StatusOcorrencia = PENDENTE`, `paga_em: date | None = None`, `lembrete_enviado_em: date | None = None`. Métodos: `esta_atrasada(hoje: date) -> bool`, `pagar(hoje: date) -> None` (levanta `OcorrenciaJaPaga` / `OcorrenciaCancelada`).
  - `tests/construtores.py`: `um_compromisso(**sobrescritas) -> Compromisso` (padrão: conta fixa "Aluguel", credor "Imobiliária", R$ 1.500,00, dia 10) e `uma_ocorrencia(**sobrescritas) -> Ocorrencia`.

- [ ] **Step 1: Testes de vencimentos**

```python
def test_data_vencimento_limita_ao_fim_do_mes():
    assert data_vencimento(2027, 2, 31) == date(2027, 2, 28)
    assert data_vencimento(2028, 2, 30) == date(2028, 2, 29)
    assert data_vencimento(2027, 4, 31) == date(2027, 4, 30)

def test_proximos_vencimentos_inclui_hoje():
    assert proximos_vencimentos(7, date(2026, 12, 7), 3) == [
        date(2026, 12, 7), date(2027, 1, 7), date(2027, 2, 7)]

def test_proximos_vencimentos_pula_dia_ja_passado_e_vira_o_ano():
    assert proximos_vencimentos(5, date(2026, 12, 7), 3) == [
        date(2027, 1, 5), date(2027, 2, 5), date(2027, 3, 5)]

def test_proximos_vencimentos_dia_31_em_meses_curtos():
    assert proximos_vencimentos(31, date(2027, 1, 31), 3) == [
        date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31)]
```

- [ ] **Step 2: Testes de `Compromisso`**

```python
def test_emprestimo_saldos():
    c = um_compromisso(tipo=TipoCompromisso.EMPRESTIMO, valor_parcela=Dinheiro(89000),
                       parcelas_total=48, parcelas_restantes=30,
                       saldo_quitacao=Dinheiro(2_100_000), saldo_quitacao_em=date(2026, 12, 1))
    assert c.saldo_nominal() == Dinheiro(2_670_000)
    assert c.economia_quitacao() == Dinheiro(570_000)
    assert not c.quitacao_desatualizada(date(2027, 1, 30))
    assert c.quitacao_desatualizada(date(2027, 1, 31))

def test_conta_fixa_nao_tem_saldo_nominal():
    assert um_compromisso().saldo_nominal() is None

def test_registrar_parcela_paga_decrementa_e_encerra_na_ultima():
    c = um_compromisso(tipo=TipoCompromisso.PARCELAMENTO, parcelas_total=2, parcelas_restantes=1)
    c.registrar_parcela_paga()
    assert c.parcelas_restantes == 0 and c.ativo is False

def test_registrar_parcela_paga_em_conta_fixa_nao_muda_nada():
    c = um_compromisso(); c.registrar_parcela_paga()
    assert c.parcelas_restantes is None and c.ativo

@pytest.mark.parametrize("campos", [
    dict(descricao="  "), dict(dia_vencimento=0), dict(dia_vencimento=32),
    dict(valor_parcela=Dinheiro(0)),
    dict(tipo=TipoCompromisso.PARCELAMENTO),                                   # sem parcelas
    dict(tipo=TipoCompromisso.PARCELAMENTO, parcelas_total=10, parcelas_restantes=11),
    dict(tipo=TipoCompromisso.PARCELAMENTO, parcelas_total=0, parcelas_restantes=0),
    dict(parcelas_total=10, parcelas_restantes=5),                             # conta fixa com parcelas
    dict(saldo_quitacao=Dinheiro(100)),                                        # quitação fora de empréstimo
])
def test_compromisso_invalido(campos):
    with pytest.raises(CompromissoInvalido):
        um_compromisso(**campos)
```

- [ ] **Step 3: Testes de `Ocorrencia`**

```python
def test_atrasada_somente_pendente_apos_vencimento():
    o = uma_ocorrencia(vencimento=date(2026, 12, 10))
    assert not o.esta_atrasada(date(2026, 12, 10))
    assert o.esta_atrasada(date(2026, 12, 11))
    o.pagar(date(2026, 12, 11))
    assert not o.esta_atrasada(date(2026, 12, 12))
    assert o.status == StatusOcorrencia.PAGA and o.paga_em == date(2026, 12, 11)

def test_pagar_duas_vezes_falha():
    o = uma_ocorrencia(); o.pagar(date(2026, 12, 7))
    with pytest.raises(OcorrenciaJaPaga):
        o.pagar(date(2026, 12, 8))

def test_pagar_cancelada_falha():
    with pytest.raises(OcorrenciaCancelada):
        uma_ocorrencia(status=StatusOcorrencia.CANCELADA).pagar(date(2026, 12, 7))
```

- [ ] **Step 4: Rodar e ver falhar** — `uv run pytest tests/dominio -v` → FAIL (ImportError).
- [ ] **Step 5: Implementar** `vencimentos.py`, `compromisso.py`, `ocorrencia.py`, `tests/construtores.py` com as assinaturas acima.
- [ ] **Step 6: Rodar e ver passar** — `uv run pytest tests/dominio -v` → PASS.
- [ ] **Step 7: Commit** — `git commit -am "feat: compromissos, ocorrencias e calculo de vencimentos"` (após `git add`).

---

### Task 3: Panorama

**Files:**
- Create: `src/financas/dominio/panorama.py`
- Test: `tests/dominio/test_panorama.py`

**Interfaces:**
- Consumes: `Compromisso`, `Ocorrencia`, `Dinheiro` (Tasks 1–2).
- Produces:
  - `@dataclass(frozen=True) class LinhaCredor: credor: str; total: Dinheiro`
  - `@dataclass(frozen=True) class Panorama`: `total_devido: Dinheiro`, `total_devido_tem_estimativa: bool`, `custo_fixo_mensal: Dinheiro`, `atrasadas: list[Ocorrencia]`, `proximos_30_dias: list[Ocorrencia]`, `por_credor: list[LinhaCredor]`, `economia_quitacao: Dinheiro`, `quitacoes_desatualizadas: list[Compromisso]`.
  - `calcular_panorama(compromissos: list[Compromisso], ocorrencias: list[Ocorrencia], hoje: date) -> Panorama`

Regras (copiar para a docstring):
- Considera só compromissos `ativo` e ocorrências `PENDENTE`.
- Dívida de PARCELAMENTO/EMPRESTIMO = `saldo_nominal()` (já inclui parcelas atrasadas; não somar de novo).
- Dívida de CARTAO = soma das ocorrências atrasadas + a primeira pendente com `vencimento >= hoje` (ou `valor_parcela` se não houver nenhuma). `total_devido_tem_estimativa` é True se alguma dessas ocorrências for `estimado`.
- CONTA_FIXA/ASSINATURA: `valor_parcela` soma em `custo_fixo_mensal`; ocorrências **atrasadas** delas somam em `total_devido` (já é dinheiro devido).
- `proximos_30_dias`: pendentes não atrasadas com `vencimento <= hoje + 30 dias`, ordenadas por data. `atrasadas`: ordenadas por data.
- `por_credor`: soma da dívida de cada compromisso agrupada por `credor`, ordem decrescente de total, sem linhas zeradas.
- `economia_quitacao`: soma de `economia_quitacao()` positivas.

- [ ] **Step 1: Escrever o teste com um cenário completo**

Hoje = 2026-12-07. Compromissos: empréstimo Caixa (R$ 890 × 30 restantes, quitação R$ 21.000 em 2026-09-01), cartão Nubank (dia 15), aluguel conta fixa R$ 1.500 (dia 5), Netflix assinatura R$ 55,90 (dia 20), parcelamento encerrado (`ativo=False`, R$ 100 × 3). Ocorrências: Nubank 2026-12-15 R$ 1.240 `estimado=True`; aluguel 2026-12-05 pendente (atrasada); Netflix 2026-12-20; empréstimo 2026-12-10; Nubank 2027-01-15 (fora dos 30 dias).

```python
def test_panorama_cenario_completo(cenario):
    p = calcular_panorama(cenario.compromissos, cenario.ocorrencias, date(2026, 12, 7))
    assert p.total_devido == Dinheiro(2_670_000 + 124_000 + 150_000)
    assert p.total_devido_tem_estimativa is True
    assert p.custo_fixo_mensal == Dinheiro(150_000 + 5_590)
    assert [o.vencimento for o in p.atrasadas] == [date(2026, 12, 5)]
    assert [o.vencimento for o in p.proximos_30_dias] == [
        date(2026, 12, 10), date(2026, 12, 15), date(2026, 12, 20)]
    assert p.por_credor[0] == LinhaCredor("Caixa", Dinheiro(2_670_000))
    assert p.economia_quitacao == Dinheiro(570_000)
    assert [c.credor for c in p.quitacoes_desatualizadas] == ["Caixa"]

def test_panorama_vazio():
    p = calcular_panorama([], [], date(2026, 12, 7))
    assert p.total_devido == Dinheiro.zero() and p.por_credor == [] and p.atrasadas == []
```

- [ ] **Step 2: Rodar e ver falhar** — `uv run pytest tests/dominio/test_panorama.py -v`.
- [ ] **Step 3: Implementar `calcular_panorama`** seguindo as regras acima.
- [ ] **Step 4: Rodar e ver passar.**
- [ ] **Step 5: Commit** — `"feat: calculo do panorama de dividas"`.

---

### Task 4: Auditoria e serialização

**Files:**
- Create: `src/financas/dominio/auditoria.py`, `src/financas/dominio/serializacao.py`
- Test: `tests/dominio/test_serializacao.py`

**Interfaces:**
- Produces:
  - `class Origem(StrEnum)`: `MANUAL`, `IA`, `LEMBRETE`, `DESFAZER`, `IMPORTACAO` (valores minúsculos).
  - `class Entidade(StrEnum)`: `COMPROMISSO`, `OCORRENCIA`.
  - `@dataclass(frozen=True) class RegistroAuditoria`: `id: str`, `momento: datetime`, `origem: Origem`, `entidade: Entidade`, `entidade_id: str`, `antes: dict | None`, `depois: dict | None`, `descricao: str`, `lote_id: str | None = None`, `desfaz_id: str | None = None`. (`antes=None` = criação.)
  - `compromisso_para_dict(c) -> dict`, `compromisso_de_dict(d) -> Compromisso`, `ocorrencia_para_dict(o) -> dict`, `ocorrencia_de_dict(d) -> Ocorrencia`. Dicts JSON-serializáveis: datas em ISO, `Dinheiro` como int de centavos, enums como `.value`.

- [ ] **Step 1: Testes de ida e volta**

```python
def test_compromisso_ida_e_volta_e_json():
    c = um_compromisso(tipo=TipoCompromisso.EMPRESTIMO, parcelas_total=48, parcelas_restantes=30,
                       saldo_quitacao=Dinheiro(2_100_000), saldo_quitacao_em=date(2026, 12, 1))
    d = compromisso_para_dict(c)
    assert json.loads(json.dumps(d)) == d
    assert compromisso_de_dict(d) == c

def test_ocorrencia_ida_e_volta():
    o = uma_ocorrencia(status=StatusOcorrencia.PAGA, paga_em=date(2026, 12, 7))
    assert ocorrencia_de_dict(json.loads(json.dumps(ocorrencia_para_dict(o)))) == o
```

- [ ] **Step 2: Rodar e ver falhar.** - [ ] **Step 3: Implementar.** - [ ] **Step 4: Rodar e ver passar.**
- [ ] **Step 5: Commit** — `"feat: registro de auditoria e serializacao"`.

---

### Task 5: Portas, fakes, propostas e cadastro de compromisso

**Files:**
- Create: `src/financas/aplicacao/__init__.py`, `aplicacao/portas.py`, `aplicacao/erros.py`, `aplicacao/propostas.py`, `aplicacao/auditar.py`, `aplicacao/ocorrencias.py`, `aplicacao/compromissos.py`, `tests/fakes.py`
- Test: `tests/aplicacao/test_propostas.py`, `tests/aplicacao/test_ocorrencias.py`, `tests/aplicacao/test_compromissos.py`

**Interfaces:**
- Consumes: domínio (Tasks 1–4).
- Produces:
  - `portas.py` (todos `Protocol`):
    - `Relogio`: `hoje() -> date`, `agora() -> datetime` (com tz).
    - `RepositorioCompromissos`: `obter(id: str) -> Compromisso | None`, `listar_ativos() -> list[Compromisso]`, `salvar(c: Compromisso) -> None` (upsert).
    - `RepositorioOcorrencias`: `obter(id) -> Ocorrencia | None`, `listar_do_compromisso(compromisso_id: str) -> list[Ocorrencia]`, `listar_pendentes() -> list[Ocorrencia]`, `salvar(o) -> None` (upsert; único por `(compromisso_id, vencimento)`).
    - `RepositorioAuditoria`: `registrar(r) -> None`, `obter(id) -> RegistroAuditoria | None`, `listar_recentes(limite: int) -> list[RegistroAuditoria]` (mais novo primeiro), `listar_do_lote(lote_id: str) -> list[RegistroAuditoria]` (ordem de registro), `foi_desfeito(id: str) -> bool` (existe registro com `desfaz_id == id`).
    - `UnidadeDeTrabalho`: atributos `compromissos`, `ocorrencias`, `auditoria`; `__enter__() -> Self`; `__exit__` faz commit sem exceção e rollback com exceção.
    - `FabricaUoW = Callable[[], UnidadeDeTrabalho]`.
    - `InterpretadorIA`: `interpretar_compromisso(texto: str, hoje: date) -> PropostaCompromisso` (levanta `InterpretacaoFalhou`).
  - `aplicacao/erros.py`: `ErroDeAplicacao(Exception)`, `NaoEncontrado`, `CampoInvalido`, `InterpretacaoFalhou(mensagem: str)`, `JaDesfeito`, `ConflitoAoDesfazer`.
  - `propostas.py`:
    - `@dataclass(frozen=True) class PropostaCompromisso`: `tipo`, `descricao`, `credor`, `valor_parcela: Dinheiro`, `dia_vencimento: int`, `parcelas_total: int | None = None`, `parcelas_restantes: int | None = None`, `saldo_quitacao: Dinheiro | None = None`; `para_compromisso(id: str, hoje: date) -> Compromisso` (preenche `saldo_quitacao_em=hoje` se houver saldo; propaga `CompromissoInvalido`); `com_campo(campo: str, texto: str) -> PropostaCompromisso`.
    - `CAMPOS_EDITAVEIS: dict[str, str]` = `{"descricao": "Descrição", "credor": "Credor/banco", "valor_parcela": "Valor da parcela", "dia_vencimento": "Dia do vencimento", "parcelas_total": "Total de parcelas", "parcelas_restantes": "Parcelas restantes", "saldo_quitacao": "Saldo para quitar hoje"}`.
    - `converter_campo(campo: str, texto: str) -> object` — texto → valor tipado (`Dinheiro.de_texto`, `int`, `str.strip`); levanta `CampoInvalido` com mensagem amigável.
  - `auditar.py`: `registrar_alteracao(uow, relogio, *, origem, entidade, entidade_id, antes: dict | None, depois: dict | None, descricao: str, lote_id: str | None = None, desfaz_id: str | None = None) -> RegistroAuditoria`.
  - `ocorrencias.py`: `sincronizar_ocorrencias(uow, compromisso: Compromisso, hoje: date, meses: int = 3) -> None`.
  - `compromissos.py`: `class ServicoCompromissos(fabrica_uow: FabricaUoW, relogio: Relogio)` com `cadastrar(proposta, origem: Origem) -> Compromisso`, `editar(id: str, campo: str, texto: str, origem: Origem) -> Compromisso`, `encerrar(id: str, origem: Origem) -> Compromisso`, `sincronizar_todos() -> None`. (`pagar` entra na Task 7.)
  - `tests/fakes.py`: `RelogioFixo(hoje: date)` (`agora()` = meio-dia de `hoje` em America/Sao_Paulo; método `avancar(dias)`), `UnidadeDeTrabalhoMemoria` (dicts compartilhados entre instâncias criadas pela mesma `FabricaMemoria`; rollback restaura cópia profunda feita no `__enter__`), `FabricaMemoria()` chamável que devolve UoWs, `InterpretadorFake(resposta: PropostaCompromisso | Exception)`.

Regras de `sincronizar_ocorrencias` (copiar para a docstring):
1. `todas = listar_do_compromisso(c.id)`; `futuras_pendentes` = PENDENTE com `vencimento >= hoje`.
2. Se `not c.ativo`: marcar todas as `futuras_pendentes` como CANCELADA e parar.
3. `esperadas = proximos_vencimentos(c.dia_vencimento, hoje, meses)`. Se `c.tipo.e_parcelado`: `limite = c.parcelas_restantes - (#pendentes com vencimento < hoje)`; `esperadas = esperadas[:max(0, limite)]`.
4. Pendentes futuras fora de `esperadas` → CANCELADA.
5. Para cada data esperada: se existe PAGA nessa data, nada; se existe CANCELADA, voltar para PENDENTE; se não existe, criar com `valor=c.valor_parcela`, `estimado=c.tipo.valor_variavel`.
6. Para toda pendente futura que permaneceu: atualizar `valor = c.valor_parcela` se `estimado` ou se o tipo não é `valor_variavel`.
Ocorrências geradas/ajustadas aqui **não** são auditadas (são derivadas do compromisso).

`cadastrar`, `editar` e `encerrar`: abrir uma UoW, aplicar, `registrar_alteracao` (origem recebida, `antes`/`depois` via serialização, descrição como "Cadastrou: Aluguel (Imobiliária)", "Editou Valor da parcela de Aluguel: R$ 1.500,00 → R$ 1.600,00", "Encerrou: Aluguel"), `sincronizar_ocorrencias`, commit. Editar `saldo_quitacao` também atualiza `saldo_quitacao_em = hoje`. Id inexistente → `NaoEncontrado`.

- [ ] **Step 1: Testes de propostas**

```python
def test_com_campo_converte_valor():
    p = uma_proposta().com_campo("valor_parcela", "1.600")
    assert p.valor_parcela == Dinheiro(160_000)

def test_com_campo_invalido():
    with pytest.raises(CampoInvalido): uma_proposta().com_campo("dia_vencimento", "dez")
    with pytest.raises(CampoInvalido): uma_proposta().com_campo("inexistente", "1")

def test_para_compromisso_marca_data_da_quitacao():
    p = uma_proposta(tipo=TipoCompromisso.EMPRESTIMO, parcelas_total=48, parcelas_restantes=30,
                     saldo_quitacao=Dinheiro(2_100_000))
    assert p.para_compromisso("x", date(2026, 12, 7)).saldo_quitacao_em == date(2026, 12, 7)
```
(`uma_proposta(**sobrescritas)` é adicionada em `tests/construtores.py`.)

- [ ] **Step 2: Testes de `sincronizar_ocorrencias`** (hoje 2026-12-07, via `FabricaMemoria`)

```python
def test_gera_tres_meses_estimados_para_cartao(): ...
    # cartão dia 15 → 2026-12-15, 2027-01-15, 2027-02-15, todas estimado=True
def test_parcelamento_respeita_parcelas_restantes(): ...
    # 2 restantes → só 2 ocorrências; nunca 3
def test_idempotente(): ...
    # chamar duas vezes → mesmas 3 ocorrências, mesmos ids
def test_mudar_dia_cancela_antigas_e_cria_novas(): ...
    # dia 15 → 20: as de 15 viram CANCELADA, surgem 20/12, 20/01, 20/02
def test_encerrado_cancela_futuras_e_mantem_pagas(): ...
def test_nao_sobrescreve_valor_confirmado_de_cartao(): ...
    # ocorrência de cartão com estimado=False mantém o valor após mudar valor_parcela
```
Cada teste tem asserts explícitos sobre `(vencimento, status, valor, estimado)` listados via `listar_do_compromisso`.

- [ ] **Step 3: Testes de `ServicoCompromissos`**

```python
def test_cadastrar_grava_audita_e_gera_ocorrencias(servico, fabrica):
    c = servico.cadastrar(uma_proposta(), Origem.MANUAL)
    with fabrica() as uow:
        assert uow.compromissos.obter(c.id) == c
        [r] = uow.auditoria.listar_recentes(10)
        assert r.antes is None and r.depois == compromisso_para_dict(c) and r.origem == Origem.MANUAL
        assert len(uow.ocorrencias.listar_do_compromisso(c.id)) == 3

def test_editar_registra_antes_e_depois(servico, fabrica): ...
    # descricao do registro contém "R$ 1.500,00 → R$ 1.600,00"
def test_editar_campo_invalido_nao_grava_nada(servico, fabrica): ...
    # dia_vencimento "40" → CompromissoInvalido; auditoria só tem o cadastro
def test_editar_inexistente(servico): ...  # NaoEncontrado
def test_encerrar(servico, fabrica): ...  # ativo False, futuras canceladas, auditado
```

- [ ] **Step 4: Rodar e ver falhar** — `uv run pytest tests/aplicacao -v`.
- [ ] **Step 5: Implementar** os módulos da lista de arquivos.
- [ ] **Step 6: Rodar e ver passar** — `uv run pytest -v`.
- [ ] **Step 7: Commit** — `"feat: portas, cadastro e edicao de compromissos com auditoria"`.

---

### Task 6: Consultas (panorama, listas)

**Files:**
- Create: `src/financas/aplicacao/consultas.py`
- Test: `tests/aplicacao/test_consultas.py`

**Interfaces:**
- Consumes: `FabricaUoW`, `Relogio`, `calcular_panorama`.
- Produces: `class ServicoConsultas(fabrica_uow, relogio)` com:
  - `panorama() -> tuple[Panorama, dict[str, Compromisso]]` (dict por id, inclui inativos referenciados por ocorrências exibidas — usar `obter` quando faltar).
  - `listar_compromissos() -> list[Compromisso]` (ativos, ordenados por tipo e descrição).
  - `obter_compromisso(id: str) -> Compromisso` (`NaoEncontrado`).
  - `pendentes_ate(dias: int = 30) -> list[tuple[Ocorrencia, Compromisso]]` (atrasadas + vencendo até `hoje + dias`, por data).

- [ ] **Step 1: Testes** — `test_panorama_usa_dados_do_repositorio`, `test_pendentes_ate_inclui_atrasadas_e_ordena`, `test_obter_compromisso_inexistente`, com asserts sobre datas e totais concretos.
- [ ] **Step 2: Ver falhar.** - [ ] **Step 3: Implementar.** - [ ] **Step 4: Ver passar.**
- [ ] **Step 5: Commit** — `"feat: servico de consultas"`.

---

### Task 7: Pagar ocorrência

**Files:**
- Modify: `src/financas/aplicacao/compromissos.py`
- Test: `tests/aplicacao/test_pagar.py`

**Interfaces:**
- Produces: `ServicoCompromissos.pagar(ocorrencia_id: str, origem: Origem) -> tuple[Ocorrencia, Compromisso]`.

Comportamento: numa UoW, `ocorrencia.pagar(hoje)`, `compromisso.registrar_parcela_paga()`, dois `registrar_alteracao` com o **mesmo `lote_id` novo** (descrição "Pagou: Empréstimo Caixa — vencimento 10/12/2026 — R$ 890,00"; o registro do compromisso só existe se ele mudou), depois `sincronizar_ocorrencias`. `OcorrenciaJaPaga`/`OcorrenciaCancelada` propagam sem gravar nada. Id inexistente → `NaoEncontrado`.

- [ ] **Step 1: Testes**

```python
def test_pagar_parcela_decrementa_e_audita_em_lote(servico, fabrica): ...
    # parcelamento 3 restantes → 2; dois registros com mesmo lote_id; ocorrência PAGA com paga_em=hoje
def test_pagar_conta_fixa_gera_um_registro(servico, fabrica): ...
def test_pagar_duas_vezes_nao_decrementa_de_novo(servico, fabrica):
    oc_id = ...
    servico.pagar(oc_id, Origem.LEMBRETE)
    with pytest.raises(OcorrenciaJaPaga):
        servico.pagar(oc_id, Origem.LEMBRETE)
    # parcelas_restantes continua 2; auditoria inalterada após a 2ª chamada
def test_pagar_ultima_parcela_encerra(servico, fabrica): ...  # ativo False, sem futuras pendentes
```

- [ ] **Step 2: Ver falhar.** - [ ] **Step 3: Implementar.** - [ ] **Step 4: Ver passar.**
- [ ] **Step 5: Commit** — `"feat: pagamento de ocorrencias"`.

---

### Task 8: Histórico e desfazer

**Files:**
- Create: `src/financas/aplicacao/historico.py`
- Test: `tests/aplicacao/test_historico.py`

**Interfaces:**
- Consumes: `RepositorioAuditoria`, serialização, `sincronizar_ocorrencias`.
- Produces:
  - `@dataclass(frozen=True) class ItemHistorico`: `alvo_id: str` (o `lote_id`, ou o id do registro se não houver lote), `momento: datetime`, `origem: Origem`, `descricao: str`, `desfeito: bool`.
  - `class ServicoHistorico(fabrica_uow, relogio)` com `listar(limite: int = 10) -> list[ItemHistorico]` (um item por lote, mais novo primeiro; descrição do lote = descrição do primeiro registro) e `desfazer(alvo_id: str) -> str` (devolve a descrição do que foi desfeito).

Algoritmo de `desfazer` (numa única UoW):
1. Registros = `listar_do_lote(alvo_id)` ou `[obter(alvo_id)]`; vazio → `NaoEncontrado`.
2. Se algum `foi_desfeito` → `JaDesfeito("Isso já foi desfeito.")`.
3. Para cada registro, em ordem **reversa**: estado atual serializado da entidade deve ser igual a `registro.depois`; senão `ConflitoAoDesfazer("<descrição> foi alterado depois. Desfaça primeiro as alterações mais recentes.")`.
4. Restaurar `antes`. Se `antes is None` (criação): compromisso → `ativo=False`; ocorrência → `CANCELADA`.
5. Registrar cada reversão com `origem=DESFAZER`, `desfaz_id=registro.id`, mesmo `lote_id` novo, descrição "Desfez: <descrição original>".
6. `sincronizar_ocorrencias` para cada compromisso afetado (direta ou via ocorrência).

- [ ] **Step 1: Testes**

```python
def test_desfazer_edicao_restaura_valor(...): ...
def test_desfazer_pagamento_volta_parcela_e_status(...): ...
    # restantes volta de 2 para 3; ocorrência volta a PENDENTE; um único desfazer pelo lote
def test_desfazer_cadastro_encerra_e_cancela_ocorrencias(...): ...
def test_desfazer_duas_vezes(...): ...  # JaDesfeito
def test_desfazer_com_alteracao_posterior_recusa_sem_mudar_nada(...):
    # editar valor para 1.600, depois para 1.700; desfazer a primeira → ConflitoAoDesfazer;
    # valor continua 1.700 e nenhum registro novo foi gravado
def test_desfazer_o_desfazer(...): ...  # reaplica a edição original
def test_listar_agrupa_lote_e_marca_desfeitos(...): ...
```

- [ ] **Step 2: Ver falhar.** - [ ] **Step 3: Implementar.** - [ ] **Step 4: Ver passar.**
- [ ] **Step 5: Commit** — `"feat: historico com desfazer"`.

---

### Task 9: Adaptador SQLite (com testes de contrato)

**Files:**
- Create: `src/financas/adaptadores/__init__.py`, `adaptadores/relogio.py`, `adaptadores/sqlite/__init__.py`, `adaptadores/sqlite/migracoes/001_inicial.sql`, `adaptadores/sqlite/conexao.py`, `adaptadores/sqlite/unidade_de_trabalho.py`
- Test: `tests/contrato/conftest.py`, `tests/contrato/test_repositorios.py`, `tests/adaptadores/test_migracoes.py`

**Interfaces:**
- Consumes: portas (Task 5).
- Produces:
  - `RelogioSistema(fuso: str = "America/Sao_Paulo")` implementando `Relogio`.
  - `abrir_conexao(caminho: Path) -> sqlite3.Connection` (`PRAGMA foreign_keys=ON`, `journal_mode=WAL`, cria diretório pai).
  - `aplicar_migracoes(conexao) -> int` (aplica `migracoes/NNN_*.sql` em ordem, registra em `versao_esquema`, devolve a versão; idempotente).
  - `class FabricaSQLite(caminho: Path)` chamável → `UnidadeDeTrabalhoSQLite` (uma conexão por UoW; commit/rollback/close no `__exit__`). Chama `aplicar_migracoes` uma vez na construção.

Esquema (`001_inicial.sql`): tabelas `compromissos`, `ocorrencias` (FK para compromissos, `UNIQUE(compromisso_id, vencimento)`), `auditoria` (`antes_json`, `depois_json` TEXT; índices em `lote_id`, `desfaz_id`, `momento`). Colunas monetárias com sufixo `_centavos INTEGER`; datas em TEXT ISO.

- [ ] **Step 1: Contrato parametrizado**

`tests/contrato/conftest.py`: fixture `fabrica` parametrizada em `["memoria", "sqlite"]` (sqlite usa `tmp_path / "t.db"`). `test_repositorios.py` cobre, para as duas: salvar/obter/upsert de compromisso; `listar_ativos` exclui inativos; unicidade `(compromisso_id, vencimento)` via upsert pelo mesmo id; `listar_pendentes`; auditoria `listar_recentes` em ordem decrescente, `listar_do_lote`, `foi_desfeito`; **rollback**: exceção dentro do `with` → nada persiste.

- [ ] **Step 2: Teste de migração** — `aplicar_migracoes` duas vezes devolve 1 nas duas e não falha.
- [ ] **Step 3: Ver falhar** — `uv run pytest tests/contrato tests/adaptadores -v`.
- [ ] **Step 4: Implementar.**
- [ ] **Step 5: Rodar a suíte inteira** — `uv run pytest -v` → PASS (fakes e SQLite com o mesmo comportamento).
- [ ] **Step 6: Commit** — `"feat: persistencia SQLite com testes de contrato"`.

---

### Task 10: Interpretador Claude

**Files:**
- Create: `src/financas/adaptadores/claude/__init__.py`, `adaptadores/claude/interpretador.py`
- Test: `tests/adaptadores/test_interpretador_claude.py`

**Interfaces:**
- Consumes: `InterpretadorIA`, `PropostaCompromisso`, `InterpretacaoFalhou`.
- Produces: `class InterpretadorClaude(cliente: anthropic.Anthropic, modelo: str = "claude-haiku-5-5")` implementando `interpretar_compromisso`.

Abordagem: `cliente.messages.create(model=..., max_tokens=1024, system=..., tools=[FERRAMENTA], tool_choice={"type": "tool", "name": "registrar_compromisso"}, messages=[{"role": "user", "content": texto}])`. `FERRAMENTA.input_schema`: `tipo` (enum dos 5 valores), `descricao`, `credor`, `valor_parcela` (string em reais, como o usuário escreveu), `dia_vencimento` (int), `parcelas_total`, `parcelas_restantes`, `saldo_quitacao` (string ou null), `campos_faltando` (array de strings). O prompt de sistema informa a data de hoje, explica os tipos e manda **não inventar**: campo não dito vai para `campos_faltando`. Conversão: valores via `Dinheiro.de_texto`. Qualquer `anthropic.APIError`, ausência de bloco `tool_use`, `campos_faltando` não vazio, `ValorInvalido` ou `CompromissoInvalido` (validar com `para_compromisso("validacao", hoje)`) → `InterpretacaoFalhou` com mensagem amigável (para faltando: "Não entendi: dia do vencimento, credor. Tente de novo com esses dados ou use /novo.").

- [ ] **Step 1: Testes com cliente falso** (objeto com `.messages.create` que devolve `SimpleNamespace(content=[SimpleNamespace(type="tool_use", name="registrar_compromisso", input={...})])` e guarda os kwargs recebidos)

```python
def test_converte_financiamento():
    p = interpretador_com({"tipo": "emprestimo", "descricao": "Financiamento do carro",
        "credor": "Caixa", "valor_parcela": "890", "dia_vencimento": 10,
        "parcelas_total": 48, "parcelas_restantes": 30, "saldo_quitacao": None,
        "campos_faltando": []}).interpretar_compromisso("...", date(2026, 12, 7))
    assert p.valor_parcela == Dinheiro(89_000) and p.parcelas_restantes == 30

def test_envia_data_de_hoje_e_forca_ferramenta(): ...
def test_campos_faltando_vira_falha_com_nomes(): ...
def test_erro_da_api_vira_falha(): ...      # cliente levanta anthropic.APIConnectionError
def test_sem_tool_use_vira_falha(): ...
def test_dados_invalidos_viram_falha(): ...  # dia_vencimento 45
```

- [ ] **Step 2: Teste de integração opcional** — marcado `@pytest.mark.integracao`, pulado sem `ANTHROPIC_API_KEY`; interpreta "financiamento do carro, 48x de 890, faltam 30, vence dia 10" e confere tipo e valores.
- [ ] **Step 3: Ver falhar.** - [ ] **Step 4: Implementar.** - [ ] **Step 5: Ver passar.**
- [ ] **Step 6: Commit** — `"feat: interpretador de compromissos com Claude"`.

---

### Task 11: Respostas, formatação e fluxo de cadastro guiado

**Files:**
- Create: `src/financas/interface/__init__.py`, `interface/respostas.py`, `interface/formatacao.py`, `interface/fluxo_cadastro.py`
- Test: `tests/interface/test_formatacao.py`, `tests/interface/test_fluxo_cadastro.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Botao: texto: str; acao: str` (`__post_init__` garante `len(acao.encode()) <= 64`).
  - `@dataclass(frozen=True) class Resposta: texto: str; botoes: tuple[tuple[Botao, ...], ...] = ()`.
  - `formatacao.py`: `formatar_data(d) -> "10/12/2026"`, `formatar_panorama(p: Panorama, compromissos: dict[str, Compromisso], hoje: date) -> str`, `formatar_compromisso(c) -> str`, `formatar_proposta(p: PropostaCompromisso) -> str`, `formatar_lembrete(l: Lembrete) -> str` (adicionar na Task 13), `formatar_item_historico(i: ItemHistorico) -> str`.
  - `class FluxoCadastro` com `iniciar() -> Resposta`, `receber(entrada: str) -> Resposta`, propriedades `concluido: bool` e `proposta: PropostaCompromisso | None`.

Textos fixados (testes verificam): panorama começa com `"💸 Você deve: R$ X"` (+ `" (inclui valores estimados)"` quando for o caso); linha `"🔁 Custo fixo mensal: R$ Y"`; seção `"⚠️ Atrasadas"` só se houver; seção `"📅 Próximos 30 dias"`; ocorrência estimada termina com `"(estimado)"`; `"💡 Quitando hoje você economizaria R$ Z"` quando > 0; `"🔄 Atualize o saldo de quitação de: Caixa"` para desatualizados. Panorama vazio: `"Nenhum compromisso cadastrado ainda. Use /novo ou me conte em uma frase."`.

Etapas do fluxo: TIPO (botões `tipo:<valor>`) → DESCRICAO → CREDOR → VALOR → DIA → [PARCELAS_TOTAL → PARCELAS_RESTANTES se parcelado] → [SALDO_QUITACAO se EMPRESTIMO; aceita "pular"] → concluído (proposta montada). Entrada inválida mantém a etapa e repete a pergunta com a mensagem do erro. Parcelas restantes > total é recusado na própria etapa.

- [ ] **Step 1: Testes de formatação** — com o cenário da Task 3: checar presença das linhas fixadas e valores; panorama vazio; `Botao` com `acao` de 65 bytes levanta `ValueError`.
- [ ] **Step 2: Testes do fluxo**

```python
def test_fluxo_completo_emprestimo():
    f = FluxoCadastro(); f.iniciar()
    for entrada in ["tipo:emprestimo", "Financiamento do carro", "Caixa", "890", "10", "48", "30", "21.000"]:
        r = f.receber(entrada)
    assert f.concluido and f.proposta.saldo_quitacao == Dinheiro(2_100_000)

def test_conta_fixa_nao_pergunta_parcelas(): ...  # conclui após DIA
def test_entrada_invalida_repete_etapa(): ...       # VALOR "abc" → texto contém "Valor inválido", etapa igual
def test_restantes_maior_que_total_recusa(): ...
def test_pular_saldo_quitacao(): ...
```

- [ ] **Step 3: Ver falhar.** - [ ] **Step 4: Implementar.** - [ ] **Step 5: Ver passar.**
- [ ] **Step 6: Commit** — `"feat: formatacao e fluxo de cadastro guiado"`.

---

### Task 12: Controlador do bot

**Files:**
- Create: `src/financas/interface/controlador.py`
- Test: `tests/interface/test_controlador_cadastro.py`, `tests/interface/test_controlador_consultas.py`

**Interfaces:**
- Consumes: `ServicoCompromissos`, `ServicoConsultas`, `ServicoHistorico`, `InterpretadorIA`, `Relogio`, `FluxoCadastro`, formatação.
- Produces: `class ControladorBot(compromissos, consultas, historico, interpretador, relogio)` com `comando(nome: str, args: str = "") -> Resposta`, `texto(mensagem: str) -> Resposta`, `acao(dados: str) -> Resposta`. Estado interno único (um usuário): `None | FluxoCadastro | PropostaPendente | EdicaoPendente`.

Comandos: `start`/`ajuda` (lista de comandos), `panorama`, `novo` (inicia `FluxoCadastro`), `compromissos` (um botão por compromisso → `comp:<id>`), `pagar` (pendentes até 30 dias, botão `pagar:<ocorrencia_id>` cada), `historico` (10 itens; botão `desfazer:<alvo_id>` nos não desfeitos), `cancelar` (limpa o estado: "Ok, cancelado.").

Ações: `tipo:*` (repasse ao fluxo); `prop:ok` → `cadastrar(proposta, Origem.IA ou MANUAL conforme a origem da proposta)`, responde com o compromisso + "Cadastrado ✅"; `prop:editar` → botões `campo:<nome>` dos campos aplicáveis; `campo:<nome>` → pede o novo valor (estado `EdicaoPendente`); `prop:descartar` → "Descartado."; `comp:<id>` → detalhes + botões `editar:<id>`, `encerrar:<id>`; `editar:<id>` → botões de campo; `encerrar:<id>` → confirmação `encerrar_ok:<id>`; `pagar:<id>` → `pagar(..., Origem.LEMBRETE)` → "Pago ✅ ..."; `desfazer:<id>` → "Desfeito: ...".

Texto livre sem estado ativo → `interpretador.interpretar_compromisso` → proposta pendente com botões Confirmar/Editar/Descartar. Texto com `FluxoCadastro` ativo → fluxo; ao concluir vira proposta pendente (origem MANUAL). Texto com `EdicaoPendente` → aplica (`proposta.com_campo` ou `compromissos.editar`) e mostra o resultado.

Erros viram resposta, nunca exceção: `ErroDeDominio`/`ErroDeAplicacao` → a mensagem da exceção; `OcorrenciaJaPaga` → "Essa conta já estava paga ✅"; ação `prop:*` sem proposta pendente → "Essa proposta expirou. Mande de novo ou use /novo."; `InterpretacaoFalhou` → a mensagem dela.

- [ ] **Step 1: Testes de cadastro** (serviços reais sobre `FabricaMemoria`, `InterpretadorFake`)

```python
def test_texto_livre_gera_proposta_e_nao_grava(ctrl, fabrica): ...
def test_confirmar_proposta_grava_com_origem_ia(ctrl, fabrica): ...
def test_editar_proposta_antes_de_confirmar(ctrl): ...
def test_ia_falhou_responde_amigavel_e_nao_grava(ctrl_ia_quebrada, fabrica):
    r = ctrl_ia_quebrada.texto("financiamento do carro")
    assert "/novo" in r.texto
    # nenhum compromisso nem registro de auditoria
def test_proposta_expirada(ctrl): ...   # acao("prop:ok") sem proposta
def test_novo_guiado_ate_confirmar(ctrl, fabrica): ...
def test_cancelar_no_meio_do_fluxo(ctrl): ...
```

- [ ] **Step 2: Testes de consultas e ações**

```python
def test_panorama_vazio(ctrl): ...
def test_pagar_pelo_botao_e_de_novo(ctrl):  # 2º clique → "já estava paga"
def test_historico_lista_e_desfaz(ctrl): ...
def test_desfazer_com_conflito_explica(ctrl): ...
def test_encerrar_pede_confirmacao(ctrl): ...
def test_todos_os_botoes_cabem_em_64_bytes(ctrl): ...  # percorre respostas de /compromissos, /pagar, /historico
```

- [ ] **Step 3: Ver falhar.** - [ ] **Step 4: Implementar.** - [ ] **Step 5: Ver passar.**
- [ ] **Step 6: Commit** — `"feat: controlador de conversa do bot"`.

---

### Task 13: Lembretes

**Files:**
- Create: `src/financas/aplicacao/lembretes.py`
- Modify: `src/financas/interface/formatacao.py` (adicionar `formatar_lembrete`)
- Test: `tests/aplicacao/test_lembretes.py`, `tests/interface/test_formatacao.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Lembrete: ocorrencia: Ocorrencia; compromisso: Compromisso; dias_restantes: int`
  - `class ServicoLembretes(fabrica_uow, relogio, dias_antecedencia: int = 3)`: `a_enviar() -> list[Lembrete]` e `marcar_enviado(ocorrencia_id: str) -> None` (grava `lembrete_enviado_em = hoje`; não auditado, é metadado).
  - `formatar_lembrete(l) -> str`: `dias_restantes == 0` → `"⏰ Vence HOJE: <descricao> (<credor>) — R$ X"`; senão `"🔔 Em N dias (dd/mm): ..."`; estimado acrescenta `" (estimado)"`.
  - Botão do lembrete (montado no adaptador): `Botao("Paguei ✅", f"pagar:{ocorrencia.id}")`.

Regra de `a_enviar`: pendentes de compromissos ativos com `vencimento == hoje` ou `vencimento == hoje + dias_antecedencia`, e `lembrete_enviado_em != hoje`; ordenados por vencimento.

- [ ] **Step 1: Testes**

```python
def test_lembra_no_dia_e_tres_dias_antes(...): ...
def test_nao_lembra_paga_nem_de_compromisso_encerrado(...): ...
def test_nao_repete_no_mesmo_dia_apos_reinicio(...):
    # a_enviar → marcar_enviado em todos → a_enviar de novo devolve []
def test_dia_seguinte_volta_a_lembrar_no_vencimento(...): ...  # enviado em D-3, lembra de novo em D
```

- [ ] **Step 2: Ver falhar.** - [ ] **Step 3: Implementar.** - [ ] **Step 4: Ver passar.**
- [ ] **Step 5: Commit** — `"feat: selecao de lembretes de vencimento"`.

---

### Task 14: Adaptador Telegram, configuração e composição

**Files:**
- Create: `src/financas/config.py`, `src/financas/adaptadores/telegram/__init__.py`, `adaptadores/telegram/bot.py`, `src/financas/main.py`, `src/financas/__main__.py`
- Test: `tests/test_config.py`, `tests/adaptadores/test_telegram.py`

**Interfaces:**
- Consumes: tudo acima.
- Produces:
  - `@dataclass(frozen=True) class Config`: `telegram_token: str`, `chat_id: int`, `anthropic_api_key: str`, `caminho_banco: Path = Path("data/financas.db")`, `pasta_backup: Path = Path("data/backups")`, `hora_lembrete: time = time(9, 0)`, `dias_antecedencia: int = 3`, `modelo_ia: str = "claude-haiku-5-5"`; `Config.de_ambiente(env: Mapping[str, str]) -> Config`. Variáveis: `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`, `ANTHROPIC_API_KEY`, `CAMINHO_BANCO`, `PASTA_BACKUP`, `HORA_LEMBRETE` ("HH:MM"), `DIAS_ANTECEDENCIA`, `MODELO_IA`. Faltando/inválidas → `ConfigInvalida` listando **todas** as chaves com problema.
  - `para_teclado(r: Resposta) -> InlineKeyboardMarkup | None` (None sem botões).
  - `construir_aplicacao(config: Config, controlador: ControladorBot, lembretes: ServicoLembretes, compromissos: ServicoCompromissos, ao_backup: Callable[[], Path]) -> telegram.ext.Application`.
  - `main() -> None`: lê `Config.de_ambiente(os.environ)`, monta `FabricaSQLite`, `RelogioSistema`, serviços, `InterpretadorClaude(anthropic.Anthropic(api_key=...), modelo)`, `ControladorBot`, chama `construir_aplicacao(...).run_polling()`. Logging INFO no stdout.

Detalhes de `construir_aplicacao`:
- Filtro `filters.Chat(chat_id=config.chat_id)` em **todos** os handlers de comando, texto e callback. Um handler de grupo separado, para updates de qualquer outro chat, só faz `logger.warning("update ignorado de chat %s", chat_id)`.
- Chamadas ao controlador via `await asyncio.to_thread(...)` (a do Claude e o SQLite são síncronos e não podem travar o loop).
- Callback: `query.answer()` e depois `edit_message_reply_markup(None)` na mensagem original para evitar clique duplo, e envio da resposta como nova mensagem.
- Job diário `job_queue.run_daily(..., time=config.hora_lembrete com tzinfo=ZoneInfo("America/Sao_Paulo"))`: `compromissos.sincronizar_todos()` → para cada `lembretes.a_enviar()`: enviar `formatar_lembrete` + botão "Paguei ✅" → `marcar_enviado` só após o envio dar certo. Depois, `ao_backup()`. Falha em um lembrete é logada e não interrompe os outros.
- Também rodar o job uma vez 10 s após iniciar (`run_once`), para lembrar no mesmo dia após reinício; a regra de `lembrete_enviado_em` evita duplicatas.
- `add_error_handler`: loga a exceção e responde "Algo deu errado, nada foi alterado. 😕" quando há chat.
- `set_my_commands` com: panorama, novo, compromissos, pagar, historico, cancelar, ajuda.

- [ ] **Step 1: Testes de config**

```python
def test_config_completa(): ...  # converte chat_id e hora "08:30"
def test_config_lista_todas_as_faltantes():
    with pytest.raises(ConfigInvalida) as e:
        Config.de_ambiente({"TELEGRAM_TOKEN": "x"})
    assert "TELEGRAM_CHAT_ID" in str(e.value) and "ANTHROPIC_API_KEY" in str(e.value)
def test_config_hora_invalida(): ...
```

- [ ] **Step 2: Testes do adaptador** — `para_teclado` (sem botões → None; linhas preservadas; `callback_data == acao`); `construir_aplicacao` com config falsa: todos os handlers de comando/texto/callback registrados têm o filtro de chat (inspecionar `app.handlers`); job diário agendado no horário e fuso certos.
- [ ] **Step 3: Ver falhar.** - [ ] **Step 4: Implementar.** - [ ] **Step 5: Ver passar** — `uv run pytest -v && uv run ruff check`.
- [ ] **Step 6: Smoke test manual** — com `.env` real: `uv run --env-file .env python -m financas`; no Telegram: `/start`, `/novo` (cadastrar conta fixa vencendo hoje), `/panorama`, `/pagar` → Paguei, `/historico` → desfazer; de outra conta, mandar mensagem e conferir que é ignorada e aparece no log. Registrar o resultado na descrição do commit.
- [ ] **Step 7: Commit** — `"feat: bot do Telegram com lembretes diarios"`.

---

### Task 15: Backup, Docker e README

**Files:**
- Create: `src/financas/adaptadores/sqlite/backup.py`, `Dockerfile`, `.dockerignore`, `README.md`
- Modify: `src/financas/main.py` (passar `ao_backup`)
- Test: `tests/adaptadores/test_backup.py`

**Interfaces:**
- Produces: `fazer_backup(origem: Path, pasta: Path, hoje: date, manter: int = 14) -> Path` — usa `sqlite3.Connection.backup` (seguro com o banco em uso), gera `financas-YYYY-MM-DD.db` (sobrescreve o do mesmo dia) e apaga os mais antigos além de `manter`.

- [ ] **Step 1: Testes**

```python
def test_backup_copia_dados(tmp_path): ...  # abre o arquivo gerado e encontra o compromisso salvo
def test_backup_mantem_apenas_14(tmp_path): ...  # 16 dias seguidos → 14 arquivos, os 2 mais antigos sumiram
def test_backup_mesmo_dia_sobrescreve(tmp_path): ...
```

- [ ] **Step 2: Ver falhar.** - [ ] **Step 3: Implementar e ligar no `main`.** - [ ] **Step 4: Ver passar.**
- [ ] **Step 5: Dockerfile** — imagem `python:3.12-slim` com uv, `uv sync --frozen --no-dev`, usuário não-root, `VOLUME /app/data`, `CMD ["uv", "run", "--no-sync", "python", "-m", "financas"]`. Verificar: `docker build -t financas-bot .` termina sem erro (se não houver Docker no ambiente, registrar como não verificado).
- [ ] **Step 6: README** — o que é; como criar o bot no @BotFather e descobrir o `chat_id`; como obter a chave da API da Anthropic; variáveis (`.env.exemplo`); rodar local; rodar com Docker (`-v` para `data/`); aviso de que os backups ficam no mesmo servidor e devem ser copiados para fora periodicamente; comandos do bot; como rodar os testes.
- [ ] **Step 7: Verificação final** — `uv run pytest -v && uv run ruff check` → tudo verde.
- [ ] **Step 8: Commit** — `"feat: backup diario, Dockerfile e README"`.
