from financas.aplicacao.portas import Relogio, UnidadeDeTrabalho
from financas.dominio.auditoria import Entidade, Origem, RegistroAuditoria
from financas.dominio.ids import novo_id


def registrar_alteracao(
    uow: UnidadeDeTrabalho,
    relogio: Relogio,
    *,
    origem: Origem,
    entidade: Entidade,
    entidade_id: str,
    antes: dict | None,
    depois: dict | None,
    descricao: str,
    lote_id: str | None = None,
    desfaz_id: str | None = None,
) -> RegistroAuditoria:
    registro = RegistroAuditoria(
        id=novo_id(),
        momento=relogio.agora(),
        origem=origem,
        entidade=entidade,
        entidade_id=entidade_id,
        antes=antes,
        depois=depois,
        descricao=descricao,
        lote_id=lote_id,
        desfaz_id=desfaz_id,
    )
    uow.auditoria.registrar(registro)
    return registro
