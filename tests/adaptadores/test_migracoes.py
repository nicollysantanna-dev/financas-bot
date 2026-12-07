from financas.adaptadores.sqlite.conexao import abrir_conexao, aplicar_migracoes


def test_migracoes_idempotentes(tmp_path):
    conexao = abrir_conexao(tmp_path / "sub" / "x.db")
    assert aplicar_migracoes(conexao) == 1
    assert aplicar_migracoes(conexao) == 1
    tabelas = {linha[0] for linha in conexao.execute("SELECT name FROM sqlite_master")}
    assert {"compromissos", "ocorrencias", "auditoria"} <= tabelas
