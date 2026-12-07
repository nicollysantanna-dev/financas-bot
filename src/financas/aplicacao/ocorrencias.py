from datetime import date

from financas.aplicacao.portas import UnidadeDeTrabalho
from financas.dominio.compromisso import Compromisso
from financas.dominio.ids import novo_id
from financas.dominio.ocorrencia import Ocorrencia, StatusOcorrencia
from financas.dominio.vencimentos import proximos_vencimentos


def sincronizar_ocorrencias(
    uow: UnidadeDeTrabalho, compromisso: Compromisso, hoje: date, meses: int = 3
) -> None:
    """Deixa as ocorrências futuras coerentes com o compromisso.

    1. Inativo: cancela as pendentes futuras.
    2. Esperadas = próximos `meses` vencimentos, sem os meses que já têm pagamento; para
       parcelados, limitadas às parcelas restantes menos as pendentes já atrasadas.
    3. Pendentes futuras fora das esperadas são canceladas.
    4. Para cada data esperada: paga → nada; cancelada → volta a pendente; inexistente → cria.
    5. Pendentes futuras recebem o valor atual, exceto valor confirmado de tipo variável.
    Ocorrências derivadas não são auditadas.
    """
    todas = uow.ocorrencias.listar_do_compromisso(compromisso.id)
    futuras_pendentes = [o for o in todas if o.pendente and o.vencimento >= hoje]

    if not compromisso.ativo:
        for o in futuras_pendentes:
            o.status = StatusOcorrencia.CANCELADA
            uow.ocorrencias.salvar(o)
        return

    # Mês que já tem pagamento está quitado: não gera outra cobrança nele, mesmo que o dia
    # de vencimento tenha mudado (evita cobrar o mesmo mês duas vezes).
    meses_pagos = {
        (o.vencimento.year, o.vencimento.month) for o in todas if o.status == StatusOcorrencia.PAGA
    }
    esperadas = [
        d
        for d in proximos_vencimentos(compromisso.dia_vencimento, hoje, meses)
        if (d.year, d.month) not in meses_pagos
    ]
    if compromisso.tipo.e_parcelado:
        atrasadas = sum(1 for o in todas if o.pendente and o.vencimento < hoje)
        limite = (compromisso.parcelas_restantes or 0) - atrasadas
        esperadas = esperadas[: max(0, limite)]
    datas_esperadas = set(esperadas)

    for o in futuras_pendentes:
        if o.vencimento not in datas_esperadas:
            o.status = StatusOcorrencia.CANCELADA
            uow.ocorrencias.salvar(o)

    por_data = {o.vencimento: o for o in todas}
    for vencimento in esperadas:
        existente = por_data.get(vencimento)
        if existente is None:
            uow.ocorrencias.salvar(
                Ocorrencia(
                    id=novo_id(),
                    compromisso_id=compromisso.id,
                    vencimento=vencimento,
                    valor=compromisso.valor_parcela,
                    estimado=compromisso.tipo.valor_variavel,
                )
            )
            continue
        if existente.status == StatusOcorrencia.PAGA:
            continue
        existente.status = StatusOcorrencia.PENDENTE
        if existente.estimado or not compromisso.tipo.valor_variavel:
            existente.valor = compromisso.valor_parcela
        uow.ocorrencias.salvar(existente)
