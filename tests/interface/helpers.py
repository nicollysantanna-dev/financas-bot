def acoes(resposta):
    return [b.acao for linha in resposta.botoes for b in linha]


def acao_com_prefixo(resposta, prefixo):
    return next(a for a in acoes(resposta) if a.startswith(prefixo))


def acao_terminando(resposta, sufixo):
    return next(a for a in acoes(resposta) if a.endswith(sufixo))
