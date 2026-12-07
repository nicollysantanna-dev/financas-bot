from financas.dominio.auditoria import Origem
from tests.construtores import uma_proposta
from tests.interface.helpers import acao_terminando, acoes


def _contagem(fabrica):
    with fabrica() as uow:
        return len(uow.compromissos.listar_ativos()), len(uow.auditoria.listar_recentes(100))


def test_texto_livre_gera_proposta_e_nao_grava(ctrl, fabrica, interpretador):
    r = ctrl.texto("aluguel 1500 dia 10 imobiliária")
    assert interpretador.textos == ["aluguel 1500 dia 10 imobiliária"]
    assert "Aluguel (Imobiliária)" in r.texto
    assert [a.split(":")[-1] for a in acoes(r)] == ["ok", "editar", "descartar"]
    assert all(a.startswith("prop:") for a in acoes(r))
    assert _contagem(fabrica) == (0, 0)


def test_confirmar_proposta_grava_com_origem_ia(ctrl, fabrica):
    ok = acao_terminando(ctrl.texto("aluguel"), ":ok")
    r = ctrl.acao(ok)
    assert "Cadastrado ✅" in r.texto
    with fabrica() as uow:
        assert uow.auditoria.listar_recentes(1)[0].origem == Origem.IA
    assert ctrl.acao(ok).texto.startswith("Essa proposta expirou")


def test_editar_proposta_antes_de_confirmar(ctrl, fabrica):
    r = ctrl.acao(acao_terminando(ctrl.texto("aluguel"), ":editar"))
    assert any(a.endswith(":valor_parcela") for a in acoes(r))
    assert not any(a.endswith(":parcelas_total") for a in acoes(r))
    ctrl.acao(acao_terminando(r, ":valor_parcela"))
    r = ctrl.texto("1.600")
    assert "R$ 1.600,00" in r.texto
    ctrl.acao(acao_terminando(r, ":ok"))
    with fabrica() as uow:
        assert uow.compromissos.listar_ativos()[0].valor_parcela.centavos == 160_000


def test_editar_proposta_com_valor_invalido_pede_de_novo(ctrl):
    r = ctrl.acao(acao_terminando(ctrl.texto("aluguel"), ":editar"))
    ctrl.acao(acao_terminando(r, ":valor_parcela"))
    r = ctrl.texto("abc")
    assert "Valor inválido" in r.texto
    r = ctrl.texto("1.600")
    assert "R$ 1.600,00" in r.texto


def test_descartar(ctrl, fabrica):
    assert ctrl.acao(acao_terminando(ctrl.texto("aluguel"), ":descartar")).texto == "Descartado."
    assert _contagem(fabrica) == (0, 0)


def test_ia_falhou_responde_amigavel_e_nao_grava(ctrl_ia_quebrada, fabrica):
    r = ctrl_ia_quebrada.texto("financiamento do carro")
    assert "/novo" in r.texto
    assert _contagem(fabrica) == (0, 0)


def test_proposta_expirada(ctrl):
    assert ctrl.acao("prop:abc:ok").texto == "Essa proposta expirou. Mande de novo ou use /novo."


def test_novo_guiado_ate_confirmar(ctrl, fabrica, interpretador):
    ctrl.comando("novo")
    ctrl.acao("tipo:conta_fixa")
    for entrada in ["Internet", "Vivo", "120", "15"]:
        r = ctrl.texto(entrada)
    assert "Internet (Vivo)" in r.texto
    ctrl.acao(acao_terminando(r, ":ok"))
    assert interpretador.textos == []  # o fluxo guiado não chama a IA
    with fabrica() as uow:
        assert uow.auditoria.listar_recentes(1)[0].origem == Origem.MANUAL


def test_cancelar_no_meio_do_fluxo(ctrl, interpretador):
    ctrl.comando("novo")
    ctrl.acao("tipo:conta_fixa")
    assert ctrl.comando("cancelar").texto == "Ok, cancelado."
    ctrl.texto("aluguel")  # volta a interpretar texto livre
    assert interpretador.textos == ["aluguel"]


def test_ajuda_lista_comandos(ctrl):
    texto = ctrl.comando("start").texto
    for comando in ["/panorama", "/novo", "/compromissos", "/pagar", "/historico", "/cancelar"]:
        assert comando in texto


def test_confirmar_proposta_antiga_nao_cadastra_a_nova(ctrl, fabrica, interpretador):
    ok_antiga = acao_terminando(ctrl.texto("aluguel"), ":ok")
    interpretador.resposta = uma_proposta(descricao="Internet", credor="Vivo")
    ok_nova = acao_terminando(ctrl.texto("internet"), ":ok")
    assert ctrl.acao(ok_antiga).texto.startswith("Essa proposta expirou")
    assert _contagem(fabrica)[0] == 0
    ctrl.acao(ok_nova)
    with fabrica() as uow:
        assert [c.descricao for c in uow.compromissos.listar_ativos()] == ["Internet"]


def test_confirmar_invalido_devolve_botoes_para_corrigir(ctrl, fabrica, interpretador):
    from financas.dominio.compromisso import TipoCompromisso

    interpretador.resposta = uma_proposta(
        tipo=TipoCompromisso.PARCELAMENTO, parcelas_total=10, parcelas_restantes=3
    )
    r = ctrl.acao(acao_terminando(ctrl.texto("geladeira"), ":editar"))
    ctrl.acao(acao_terminando(r, ":parcelas_restantes"))
    r = ctrl.acao(acao_terminando(ctrl.texto("11"), ":ok"))
    assert "parcelas restantes" in r.texto.lower()
    assert any(a.endswith(":editar") for a in acoes(r))
    assert _contagem(fabrica)[0] == 0
