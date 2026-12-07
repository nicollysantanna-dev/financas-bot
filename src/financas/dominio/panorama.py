"""Panorama: a resposta para 'quanto eu devo, para quem e quando vence?'."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from financas.dominio.compromisso import Compromisso, TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.ocorrencia import Ocorrencia


@dataclass(frozen=True)
class LinhaCredor:
    credor: str
    total: Dinheiro


@dataclass(frozen=True)
class Panorama:
    total_devido: Dinheiro
    total_devido_tem_estimativa: bool
    custo_fixo_mensal: Dinheiro
    atrasadas: list[Ocorrencia]
    proximos_30_dias: list[Ocorrencia]
    por_credor: list[LinhaCredor]
    economia_quitacao: Dinheiro
    quitacoes_desatualizadas: list[Compromisso]


def _divida_do_cartao(
    cartao: Compromisso, pendentes: list[Ocorrencia], hoje: date
) -> tuple[Dinheiro, bool]:
    """Atrasadas + a próxima fatura em aberto (ou o valor de referência se não houver)."""
    atrasadas = [o for o in pendentes if o.vencimento < hoje]
    futuras = sorted((o for o in pendentes if o.vencimento >= hoje), key=lambda o: o.vencimento)
    consideradas = atrasadas + futuras[:1]
    if not consideradas:
        return cartao.valor_parcela, False
    total = sum((o.valor for o in consideradas), Dinheiro.zero())
    return total, any(o.estimado for o in consideradas)


def calcular_panorama(
    compromissos: list[Compromisso], ocorrencias: list[Ocorrencia], hoje: date
) -> Panorama:
    """Calcula o panorama financeiro.

    Regras:
    - Só compromissos ativos e ocorrências pendentes.
    - Parcelamento/empréstimo: dívida = saldo nominal (já inclui parcelas atrasadas).
    - Cartão: dívida = atrasadas + próxima fatura pendente (ou valor de referência).
    - Conta fixa/assinatura: valor entra no custo fixo mensal; só as atrasadas
      somam ao total devido. Total devido e custo fixo nunca são somados.
    """
    ativos = {c.id: c for c in compromissos if c.ativo}
    pendentes = [o for o in ocorrencias if o.pendente and o.compromisso_id in ativos]
    pendentes_por_compromisso: dict[str, list[Ocorrencia]] = defaultdict(list)
    for o in pendentes:
        pendentes_por_compromisso[o.compromisso_id].append(o)

    total = Dinheiro.zero()
    tem_estimativa = False
    custo_fixo = Dinheiro.zero()
    por_credor: dict[str, Dinheiro] = defaultdict(Dinheiro.zero)
    economia = Dinheiro.zero()

    for c in ativos.values():
        pendentes_dele = pendentes_por_compromisso[c.id]
        if c.tipo == TipoCompromisso.CARTAO:
            divida, estimado = _divida_do_cartao(c, pendentes_dele, hoje)
            tem_estimativa = tem_estimativa or estimado
        elif c.tipo.e_parcelado:
            divida = c.saldo_nominal() or Dinheiro.zero()
            ganho = c.economia_quitacao()
            if ganho is not None and ganho.centavos > 0:
                economia = economia + ganho
        else:
            custo_fixo = custo_fixo + c.valor_parcela
            atrasadas = [o for o in pendentes_dele if o.esta_atrasada(hoje)]
            total = total + sum((o.valor for o in atrasadas), Dinheiro.zero())
            continue
        total = total + divida
        por_credor[c.credor] = por_credor[c.credor] + divida

    limite = hoje + timedelta(days=30)
    atrasadas = sorted((o for o in pendentes if o.esta_atrasada(hoje)), key=lambda o: o.vencimento)
    proximos = sorted(
        (o for o in pendentes if hoje <= o.vencimento <= limite), key=lambda o: o.vencimento
    )
    linhas = sorted(
        (LinhaCredor(credor, valor) for credor, valor in por_credor.items() if valor.centavos),
        key=lambda linha: linha.total,
        reverse=True,
    )
    desatualizadas = [c for c in ativos.values() if c.quitacao_desatualizada(hoje)]
    return Panorama(
        total_devido=total,
        total_devido_tem_estimativa=tem_estimativa,
        custo_fixo_mensal=custo_fixo,
        atrasadas=atrasadas,
        proximos_30_dias=proximos,
        por_credor=linhas,
        economia_quitacao=economia,
        quitacoes_desatualizadas=desatualizadas,
    )
