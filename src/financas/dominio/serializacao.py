"""Conversão entre entidades e dicts JSON-serializáveis (usado pela auditoria)."""

from __future__ import annotations

from datetime import date

from financas.dominio.compromisso import Compromisso, TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.ocorrencia import Ocorrencia, StatusOcorrencia


def _data(valor: date | None) -> str | None:
    return valor.isoformat() if valor else None


def _de_data(valor: str | None) -> date | None:
    return date.fromisoformat(valor) if valor else None


def _centavos(valor: Dinheiro | None) -> int | None:
    return valor.centavos if valor is not None else None


def _de_centavos(valor: int | None) -> Dinheiro | None:
    return Dinheiro(valor) if valor is not None else None


def compromisso_para_dict(c: Compromisso) -> dict:
    return {
        "id": c.id,
        "descricao": c.descricao,
        "credor": c.credor,
        "tipo": c.tipo.value,
        "valor_parcela": c.valor_parcela.centavos,
        "dia_vencimento": c.dia_vencimento,
        "parcelas_total": c.parcelas_total,
        "parcelas_restantes": c.parcelas_restantes,
        "saldo_quitacao": _centavos(c.saldo_quitacao),
        "saldo_quitacao_em": _data(c.saldo_quitacao_em),
        "ativo": c.ativo,
    }


def compromisso_de_dict(d: dict) -> Compromisso:
    return Compromisso(
        id=d["id"],
        descricao=d["descricao"],
        credor=d["credor"],
        tipo=TipoCompromisso(d["tipo"]),
        valor_parcela=Dinheiro(d["valor_parcela"]),
        dia_vencimento=d["dia_vencimento"],
        parcelas_total=d["parcelas_total"],
        parcelas_restantes=d["parcelas_restantes"],
        saldo_quitacao=_de_centavos(d["saldo_quitacao"]),
        saldo_quitacao_em=_de_data(d["saldo_quitacao_em"]),
        ativo=d["ativo"],
    )


def ocorrencia_para_dict(o: Ocorrencia) -> dict:
    return {
        "id": o.id,
        "compromisso_id": o.compromisso_id,
        "vencimento": o.vencimento.isoformat(),
        "valor": o.valor.centavos,
        "estimado": o.estimado,
        "status": o.status.value,
        "paga_em": _data(o.paga_em),
        "lembrete_enviado_em": _data(o.lembrete_enviado_em),
    }


def ocorrencia_de_dict(d: dict) -> Ocorrencia:
    return Ocorrencia(
        id=d["id"],
        compromisso_id=d["compromisso_id"],
        vencimento=date.fromisoformat(d["vencimento"]),
        valor=Dinheiro(d["valor"]),
        estimado=d["estimado"],
        status=StatusOcorrencia(d["status"]),
        paga_em=_de_data(d["paga_em"]),
        lembrete_enviado_em=_de_data(d["lembrete_enviado_em"]),
    )
