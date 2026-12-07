from financas.dominio.auditoria import Origem
from tests.interface.helpers import acoes


def _contagem(fabrica):
    with fabrica() as uow:
        return len(uow.compromissos.listar_ativos()), len(uow.auditoria.listar_recentes(100))


def test_texto_livre_gera_proposta_e_nao_grava(ctrl, fabrica, interpretador):
    r = ctrl.texto("aluguel 1500 dia 10 imobiliária")
    assert interpretador.textos == ["aluguel 1500 dia 10 imobiliária"]
    assert "Aluguel (Imobiliária)" in r.texto
    assert acoes(r) == ["prop:ok", "prop:editar", "prop:descartar"]
    assert _contagem(fabrica) == (0, 0)


def test_confirmar_proposta_grava_com_origem_ia(ctrl, fabrica):
    ctrl.texto("aluguel")
    r = ctrl.acao("prop:ok")
    assert "Cadastrado ✅" in r.texto
    with fabrica() as uow:
        assert uow.auditoria.listar_recentes(1)[0].origem == Origem.IA
    assert ctrl.acao("prop:ok").texto.startswith("Essa proposta expirou")


def test_editar_proposta_antes_de_confirmar(ctrl, fabrica):
    ctrl.texto("aluguel")
    r = ctrl.acao("prop:editar")
    assert "campo:valor_parcela" in acoes(r) and "campo:parcelas_total" not in acoes(r)
    ctrl.acao("campo:valor_parcela")
    r = ctrl.texto("1.600")
    assert "R$ 1.600,00" in r.texto and "prop:ok" in acoes(r)
    ctrl.acao("prop:ok")
    with fabrica() as uow:
        assert uow.compromissos.listar_ativos()[0].valor_parcela.centavos == 160_000


def test_editar_proposta_com_valor_invalido_pede_de_novo(ctrl):
    ctrl.texto("aluguel")
    ctrl.acao("prop:editar")
    ctrl.acao("campo:valor_parcela")
    r = ctrl.texto("abc")
    assert "Valor inválido" in r.texto
    r = ctrl.texto("1.600")
    assert "R$ 1.600,00" in r.texto


def test_descartar(ctrl, fabrica):
    ctrl.texto("aluguel")
    assert ctrl.acao("prop:descartar").texto == "Descartado."
    assert _contagem(fabrica) == (0, 0)


def test_ia_falhou_responde_amigavel_e_nao_grava(ctrl_ia_quebrada, fabrica):
    r = ctrl_ia_quebrada.texto("financiamento do carro")
    assert "/novo" in r.texto
    assert _contagem(fabrica) == (0, 0)


def test_proposta_expirada(ctrl):
    assert ctrl.acao("prop:ok").texto == "Essa proposta expirou. Mande de novo ou use /novo."


def test_novo_guiado_ate_confirmar(ctrl, fabrica, interpretador):
    ctrl.comando("novo")
    ctrl.acao("tipo:conta_fixa")
    for entrada in ["Internet", "Vivo", "120", "15"]:
        r = ctrl.texto(entrada)
    assert "Internet (Vivo)" in r.texto and "prop:ok" in acoes(r)
    ctrl.acao("prop:ok")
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
