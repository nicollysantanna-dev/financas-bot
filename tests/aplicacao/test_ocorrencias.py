from datetime import date

from financas.aplicacao.ocorrencias import sincronizar_ocorrencias
from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.dominio.ocorrencia import StatusOcorrencia
from tests.construtores import um_compromisso

HOJE = date(2026, 12, 7)
P, C, PG = StatusOcorrencia.PENDENTE, StatusOcorrencia.CANCELADA, StatusOcorrencia.PAGA


def _sincronizar(fabrica, c, hoje=HOJE):
    with fabrica() as uow:
        uow.compromissos.salvar(c)
        sincronizar_ocorrencias(uow, c, hoje)


def _estado(fabrica, cid="c1"):
    with fabrica() as uow:
        return [
            (o.vencimento, o.status, o.valor.centavos, o.estimado)
            for o in uow.ocorrencias.listar_do_compromisso(cid)
        ]


def test_gera_tres_meses_estimados_para_cartao(fabrica):
    c = um_compromisso(tipo=TipoCompromisso.CARTAO, dia_vencimento=15, valor_parcela=Dinheiro(1000))
    _sincronizar(fabrica, c)
    assert _estado(fabrica) == [
        (date(2026, 12, 15), P, 1000, True),
        (date(2027, 1, 15), P, 1000, True),
        (date(2027, 2, 15), P, 1000, True),
    ]


def test_parcelamento_respeita_parcelas_restantes(fabrica):
    c = um_compromisso(
        tipo=TipoCompromisso.PARCELAMENTO,
        parcelas_total=10,
        parcelas_restantes=2,
        valor_parcela=Dinheiro(500),
    )
    _sincronizar(fabrica, c)
    assert _estado(fabrica) == [
        (date(2026, 12, 10), P, 500, False),
        (date(2027, 1, 10), P, 500, False),
    ]


def test_idempotente(fabrica):
    c = um_compromisso()
    _sincronizar(fabrica, c)
    with fabrica() as uow:
        ids = [o.id for o in uow.ocorrencias.listar_do_compromisso("c1")]
    _sincronizar(fabrica, c)
    with fabrica() as uow:
        assert [o.id for o in uow.ocorrencias.listar_do_compromisso("c1")] == ids
    assert len(ids) == 3


def test_mudar_dia_cancela_antigas_e_cria_novas(fabrica):
    c = um_compromisso(dia_vencimento=15)
    _sincronizar(fabrica, c)
    c.dia_vencimento = 20
    _sincronizar(fabrica, c)
    estado = _estado(fabrica)
    assert [(d, s) for d, s, _, _ in estado] == [
        (date(2026, 12, 15), C),
        (date(2026, 12, 20), P),
        (date(2027, 1, 15), C),
        (date(2027, 1, 20), P),
        (date(2027, 2, 15), C),
        (date(2027, 2, 20), P),
    ]


def test_voltar_ao_dia_antigo_reativa_canceladas(fabrica):
    c = um_compromisso(dia_vencimento=15)
    _sincronizar(fabrica, c)
    c.dia_vencimento = 20
    _sincronizar(fabrica, c)
    c.dia_vencimento = 15
    _sincronizar(fabrica, c)
    pendentes = [d for d, s, _, _ in _estado(fabrica) if s == P]
    assert pendentes == [date(2026, 12, 15), date(2027, 1, 15), date(2027, 2, 15)]


def test_encerrado_cancela_futuras_e_mantem_pagas(fabrica):
    c = um_compromisso()
    _sincronizar(fabrica, c)
    with fabrica() as uow:
        primeira = uow.ocorrencias.listar_do_compromisso("c1")[0]
        primeira.pagar(HOJE)
        uow.ocorrencias.salvar(primeira)
    c.ativo = False
    _sincronizar(fabrica, c)
    assert [s for _, s, _, _ in _estado(fabrica)] == [PG, C, C]


def test_paga_no_mes_nao_e_recriada(fabrica):
    c = um_compromisso()
    _sincronizar(fabrica, c)
    with fabrica() as uow:
        primeira = uow.ocorrencias.listar_do_compromisso("c1")[0]
        primeira.pagar(HOJE)
        uow.ocorrencias.salvar(primeira)
    _sincronizar(fabrica, c)
    assert [s for _, s, _, _ in _estado(fabrica)] == [PG, P, P]


def test_nao_sobrescreve_valor_confirmado_de_cartao(fabrica):
    c = um_compromisso(tipo=TipoCompromisso.CARTAO, dia_vencimento=15, valor_parcela=Dinheiro(1000))
    _sincronizar(fabrica, c)
    with fabrica() as uow:
        primeira = uow.ocorrencias.listar_do_compromisso("c1")[0]
        primeira.valor, primeira.estimado = Dinheiro(1234), False
        uow.ocorrencias.salvar(primeira)
    c.valor_parcela = Dinheiro(2000)
    _sincronizar(fabrica, c)
    assert [v for _, _, v, _ in _estado(fabrica)] == [1234, 2000, 2000]


def test_parcelado_com_atrasada_reduz_futuras(fabrica):
    c = um_compromisso(
        tipo=TipoCompromisso.PARCELAMENTO,
        parcelas_total=10,
        parcelas_restantes=2,
        dia_vencimento=10,
    )
    _sincronizar(fabrica, c, hoje=date(2026, 12, 1))
    _sincronizar(fabrica, c, hoje=date(2026, 12, 15))  # a de 10/12 ficou atrasada
    pendentes = [d for d, s, _, _ in _estado(fabrica) if s == P]
    assert pendentes == [date(2026, 12, 10), date(2027, 1, 10)]


def _pagar_primeira(fabrica, hoje=HOJE):
    with fabrica() as uow:
        primeira = uow.ocorrencias.listar_do_compromisso("c1")[0]
        primeira.pagar(hoje)
        uow.ocorrencias.salvar(primeira)


def test_mudar_dia_depois_de_pagar_nao_duplica_o_mes(fabrica):
    c = um_compromisso(tipo=TipoCompromisso.PARCELAMENTO, parcelas_total=10, parcelas_restantes=5)
    _sincronizar(fabrica, c)
    _pagar_primeira(fabrica)  # paga 10/12
    c.parcelas_restantes = 4
    c.dia_vencimento = 20
    _sincronizar(fabrica, c, hoje=date(2026, 12, 11))
    pendentes = [d for d, s, _, _ in _estado(fabrica) if s == P]
    assert pendentes == [date(2027, 1, 20), date(2027, 2, 20)]  # horizonte de 3 meses


def test_pagar_adiantado_mantem_proxima_parcela(fabrica):
    c = um_compromisso(tipo=TipoCompromisso.PARCELAMENTO, parcelas_total=10, parcelas_restantes=2)
    _sincronizar(fabrica, c)
    _pagar_primeira(fabrica)  # paga 10/12 em 07/12
    c.parcelas_restantes = 1
    _sincronizar(fabrica, c)
    pendentes = [d for d, s, _, _ in _estado(fabrica) if s == P]
    assert pendentes == [date(2027, 1, 10)]
