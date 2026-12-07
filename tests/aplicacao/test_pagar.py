import pytest

from financas.aplicacao.erros import NaoEncontrado
from financas.dominio.auditoria import Entidade, Origem
from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.erros import OcorrenciaJaPaga
from financas.dominio.ocorrencia import StatusOcorrencia
from tests.construtores import uma_proposta


def _parcelamento(servico, restantes=3):
    return servico.cadastrar(
        uma_proposta(
            tipo=TipoCompromisso.PARCELAMENTO,
            descricao="Geladeira",
            credor="Loja",
            valor_parcela=Dinheiro(10_000),
            parcelas_total=10,
            parcelas_restantes=restantes,
        ),
        Origem.MANUAL,
    )


def _primeira(fabrica, cid):
    with fabrica() as uow:
        return uow.ocorrencias.listar_do_compromisso(cid)[0]


def test_pagar_parcela_decrementa_e_audita_em_lote(servico, fabrica, relogio):
    c = _parcelamento(servico)
    oc = _primeira(fabrica, c.id)
    paga, compromisso = servico.pagar(oc.id, Origem.LEMBRETE)
    assert paga.status == StatusOcorrencia.PAGA and paga.paga_em == relogio.hoje()
    assert compromisso.parcelas_restantes == 2
    with fabrica() as uow:
        r1, r2 = uow.auditoria.listar_recentes(2)
        assert r1.lote_id is not None and r1.lote_id == r2.lote_id
        assert {r1.entidade, r2.entidade} == {Entidade.OCORRENCIA, Entidade.COMPROMISSO}
        registro_oc = next(r for r in (r1, r2) if r.entidade == Entidade.OCORRENCIA)
        assert registro_oc.descricao == (
            "Pagou: Geladeira (Loja) — vencimento 10/12/2026 — R$ 100,00"
        )
        assert uow.compromissos.obter(c.id).parcelas_restantes == 2


def test_pagar_conta_fixa_gera_um_registro(servico, fabrica):
    c = servico.cadastrar(uma_proposta(), Origem.MANUAL)
    servico.pagar(_primeira(fabrica, c.id).id, Origem.LEMBRETE)
    with fabrica() as uow:
        recentes = uow.auditoria.listar_recentes(10)
        assert len(recentes) == 2  # cadastro + pagamento
        assert recentes[0].entidade == Entidade.OCORRENCIA and recentes[0].lote_id
        # a próxima ocorrência continua existindo e uma nova não foi criada à toa
        pendentes = [o for o in uow.ocorrencias.listar_do_compromisso(c.id) if o.pendente]
        assert len(pendentes) == 2


def test_pagar_duas_vezes_nao_decrementa_de_novo(servico, fabrica):
    c = _parcelamento(servico)
    oc_id = _primeira(fabrica, c.id).id
    servico.pagar(oc_id, Origem.LEMBRETE)
    with fabrica() as uow:
        registros = len(uow.auditoria.listar_recentes(100))
    with pytest.raises(OcorrenciaJaPaga):
        servico.pagar(oc_id, Origem.LEMBRETE)
    with fabrica() as uow:
        assert uow.compromissos.obter(c.id).parcelas_restantes == 2
        assert len(uow.auditoria.listar_recentes(100)) == registros


def test_pagar_ultima_parcela_encerra(servico, fabrica):
    c = _parcelamento(servico, restantes=1)
    _, compromisso = servico.pagar(_primeira(fabrica, c.id).id, Origem.LEMBRETE)
    assert compromisso.ativo is False
    with fabrica() as uow:
        assert not [o for o in uow.ocorrencias.listar_do_compromisso(c.id) if o.pendente]


def test_pagar_inexistente(servico):
    with pytest.raises(NaoEncontrado):
        servico.pagar("nada", Origem.LEMBRETE)
