from financas.dominio.compromisso import TipoCompromisso
from financas.dominio.dinheiro import Dinheiro
from financas.interface.fluxo_cadastro import FluxoCadastro


def _responder(fluxo, *entradas):
    resposta = None
    for entrada in entradas:
        resposta = fluxo.receber(entrada)
    return resposta


def test_iniciar_mostra_botoes_de_tipo():
    r = FluxoCadastro().iniciar()
    acoes = [b.acao for linha in r.botoes for b in linha]
    assert acoes == [f"tipo:{t.value}" for t in TipoCompromisso]


def test_fluxo_completo_emprestimo():
    f = FluxoCadastro()
    f.iniciar()
    _responder(
        f, "tipo:emprestimo", "Financiamento do carro", "Caixa", "890", "10", "48", "30", "21.000"
    )
    assert f.concluido
    assert f.proposta.tipo == TipoCompromisso.EMPRESTIMO
    assert f.proposta.parcelas_restantes == 30
    assert f.proposta.saldo_quitacao == Dinheiro(2_100_000)


def test_conta_fixa_nao_pergunta_parcelas():
    f = FluxoCadastro()
    f.iniciar()
    _responder(f, "tipo:conta_fixa", "Aluguel", "Imobiliária", "1.500", "5")
    assert f.concluido and f.proposta.parcelas_total is None
    assert f.proposta.valor_parcela == Dinheiro(150_000) and f.proposta.dia_vencimento == 5


def test_entrada_invalida_repete_etapa():
    f = FluxoCadastro()
    f.iniciar()
    _responder(f, "tipo:conta_fixa", "Aluguel", "Imobiliária")
    r = f.receber("abc")
    assert "Valor inválido" in r.texto and not f.concluido
    _responder(f, "1500", "5")
    assert f.concluido


def test_tipo_digitado_em_vez_de_botao_e_recusado():
    f = FluxoCadastro()
    f.iniciar()
    r = f.receber("qualquer coisa")
    assert r.botoes and not f.concluido


def test_dia_fora_do_intervalo_recusa():
    f = FluxoCadastro()
    f.iniciar()
    r = _responder(f, "tipo:assinatura", "Netflix", "Netflix", "55,90", "32")
    assert "1 e 31" in r.texto and not f.concluido


def test_restantes_maior_que_total_recusa():
    f = FluxoCadastro()
    f.iniciar()
    r = _responder(f, "tipo:parcelamento", "Geladeira", "Loja", "100", "10", "10", "11")
    assert "10" in r.texto and not f.concluido
    _responder(f, "3")
    assert f.concluido and f.proposta.parcelas_restantes == 3


def test_pular_saldo_quitacao():
    f = FluxoCadastro()
    f.iniciar()
    _responder(f, "tipo:emprestimo", "Consignado", "Itaú", "500", "1", "24", "20", "pular")
    assert f.concluido and f.proposta.saldo_quitacao is None
