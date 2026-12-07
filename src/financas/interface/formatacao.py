"""Textos das mensagens (texto puro, sem parse_mode)."""

from __future__ import annotations

from datetime import date

from financas.aplicacao.historico import ItemHistorico
from financas.aplicacao.lembretes import Lembrete
from financas.aplicacao.propostas import PropostaCompromisso
from financas.dominio.compromisso import Compromisso
from financas.dominio.ocorrencia import Ocorrencia
from financas.dominio.panorama import Panorama

PANORAMA_VAZIO = "Nenhum compromisso cadastrado ainda. Use /novo ou me conte em uma frase."


def formatar_data(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _linha_ocorrencia(o: Ocorrencia, compromissos: dict[str, Compromisso]) -> str:
    c = compromissos.get(o.compromisso_id)
    nome = f"{c.descricao} ({c.credor})" if c else "Compromisso removido"
    sufixo = " (estimado)" if o.estimado else ""
    return f"• {o.vencimento:%d/%m} {nome} — {o.valor.formatar()}{sufixo}"


def formatar_panorama(p: Panorama, compromissos: dict[str, Compromisso], hoje: date) -> str:
    if not compromissos:
        return PANORAMA_VAZIO
    estimado = " (inclui valores estimados)" if p.total_devido_tem_estimativa else ""
    linhas = [f"💸 Você deve: {p.total_devido.formatar()}{estimado}"]
    linhas += [f"• {linha.credor}: {linha.total.formatar()}" for linha in p.por_credor]
    linhas.append(f"🔁 Custo fixo mensal: {p.custo_fixo_mensal.formatar()}")
    if p.economia_quitacao.centavos > 0:
        linhas.append(f"💡 Quitando hoje você economizaria {p.economia_quitacao.formatar()}")
    if p.atrasadas:
        linhas += ["", "⚠️ Atrasadas"]
        linhas += [_linha_ocorrencia(o, compromissos) for o in p.atrasadas]
    linhas += ["", "📅 Próximos 30 dias"]
    if p.proximos_30_dias:
        linhas += [_linha_ocorrencia(o, compromissos) for o in p.proximos_30_dias]
    else:
        linhas.append("Nada vencendo. 🎉")
    if p.quitacoes_desatualizadas:
        credores = ", ".join(c.credor for c in p.quitacoes_desatualizadas)
        linhas += ["", f"🔄 Atualize o saldo de quitação de: {credores}"]
    return "\n".join(linhas)


def _detalhes(tipo, descricao, credor, valor_parcela, dia, total, restantes, saldo, saldo_em):
    linhas = [
        f"{descricao} ({credor})",
        f"{tipo.rotulo}: {valor_parcela.formatar()} todo dia {dia}",
    ]
    if tipo.e_parcelado:
        linhas.append(f"{restantes} de {total} parcelas restantes")
    if saldo is not None:
        quando = f" (em {formatar_data(saldo_em)})" if saldo_em else ""
        linhas.append(f"Saldo para quitar: {saldo.formatar()}{quando}")
    return "\n".join(linhas)


def formatar_compromisso(c: Compromisso) -> str:
    return _detalhes(
        c.tipo,
        c.descricao,
        c.credor,
        c.valor_parcela,
        c.dia_vencimento,
        c.parcelas_total,
        c.parcelas_restantes,
        c.saldo_quitacao,
        c.saldo_quitacao_em,
    )


def formatar_proposta(p: PropostaCompromisso) -> str:
    detalhes = _detalhes(
        p.tipo,
        p.descricao,
        p.credor,
        p.valor_parcela,
        p.dia_vencimento,
        p.parcelas_total,
        p.parcelas_restantes,
        p.saldo_quitacao,
        None,
    )
    return f"Entendi assim:\n\n{detalhes}\n\nPosso cadastrar?"


def formatar_item_historico(i: ItemHistorico) -> str:
    sufixo = " (desfeito)" if i.desfeito else ""
    return f"{i.momento:%d/%m %H:%M} · {i.descricao}{sufixo}"


def formatar_lembrete(lembrete: Lembrete) -> str:
    o, c = lembrete.ocorrencia, lembrete.compromisso
    sufixo = " (estimado)" if o.estimado else ""
    corpo = f"{c.descricao} ({c.credor}) — {o.valor.formatar()}{sufixo}"
    if lembrete.dias_restantes == 0:
        return f"⏰ Vence HOJE: {corpo}"
    return f"🔔 Em {lembrete.dias_restantes} dias ({o.vencimento:%d/%m}): {corpo}"
