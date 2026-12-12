"""Testes das regras: senhas, sessões, administração, carteira e cotações."""

import pandas as pd
import pytest

from nucleo import autenticacao as auth
from nucleo import banco, cotacoes


def novo_usuario(admin, usuario="bia"):
    temporaria = auth.criar_usuario(admin["id"], "Bia Silva", usuario, "bia@exemplo.com")
    ident = next(u["id"] for u in auth.listar_usuarios() if u["usuario"] == usuario)
    return ident, temporaria


def test_primeiro_admin_so_uma_vez(admin, senha):
    auth.criar_primeiro_admin("Outro", "outro", "o@exemplo.com", senha)
    assert [u["usuario"] for u in auth.listar_usuarios()] == ["ana"]


def test_senha_nunca_fica_legivel(admin, tmp_path):
    _, temporaria = novo_usuario(admin)
    gravado = b"".join(p.read_bytes() for p in tmp_path.glob("app.db*"))
    assert admin["senha"].encode() not in gravado
    assert temporaria.encode() not in gravado


def test_login_e_logout(admin):
    token = auth.entrar(" ANA ", admin["senha"])
    assert auth.usuario_da_sessao(token)["usuario"] == "ana"
    auth.sair(token)
    assert auth.usuario_da_sessao(token) is None


@pytest.mark.parametrize("usuario", ["ana", "ninguem"])
def test_senha_errada_e_bloqueio(admin, usuario):
    for _ in range(4):
        with pytest.raises(auth.ErroRegra, match="incorretos"):
            auth.entrar(usuario, "errada-errada")
    with pytest.raises(auth.ErroRegra, match="Muitas tentativas"):
        auth.entrar(usuario, "errada-errada")
    with pytest.raises(auth.ErroRegra, match="Muitas tentativas"):
        auth.entrar(usuario, admin["senha"])


def test_sessao_vence(admin):
    token = auth.entrar("ana", admin["senha"])
    with banco.transacao() as conexao:
        conexao.execute("UPDATE sessoes SET expira_em = 0")
    assert auth.usuario_da_sessao(token) is None


def test_senha_temporaria(admin, senha):
    _, temporaria = novo_usuario(admin)
    token = auth.entrar("bia", temporaria)
    assert auth.usuario_da_sessao(token)["senha_temporaria"]
    with pytest.raises(auth.ErroRegra, match="pelo menos"):
        auth.trocar_senha(token, None, "curta", "curta")
    with pytest.raises(auth.ErroRegra, match="não são iguais"):
        auth.trocar_senha(token, None, senha, senha + "x")
    with pytest.raises(auth.ErroRegra, match="diferente"):
        auth.trocar_senha(token, None, temporaria, temporaria)
    nova = senha + "-nova"
    auth.trocar_senha(token, None, nova, nova)
    assert not auth.usuario_da_sessao(token)["senha_temporaria"]
    # Depois disso, a senha atual passa a ser obrigatória
    with pytest.raises(auth.ErroRegra, match="senha atual"):
        auth.trocar_senha(token, None, senha, senha)
    with pytest.raises(auth.ErroRegra, match="incorreta"):
        auth.trocar_senha(token, "errada-errada", senha, senha)


def test_trocar_senha_desconecta_outros_aparelhos(admin, senha):
    aqui, la = auth.entrar("ana", admin["senha"]), auth.entrar("ana", admin["senha"])
    nova = senha + "-nova"
    auth.trocar_senha(aqui, admin["senha"], nova, nova)
    assert auth.usuario_da_sessao(aqui)
    assert auth.usuario_da_sessao(la) is None


def test_redefinir_senha(admin):
    bia, temporaria = novo_usuario(admin)
    token = auth.entrar("bia", temporaria)
    nova = auth.redefinir_senha(admin["id"], bia)
    assert auth.usuario_da_sessao(token) is None
    with pytest.raises(auth.ErroRegra):
        auth.entrar("bia", temporaria)
    assert auth.entrar("bia", nova)
    with pytest.raises(auth.ErroRegra, match="Minha conta"):
        auth.redefinir_senha(admin["id"], admin["id"])


def test_recuperar_admin(admin):
    nova = auth.recuperar_admin("ana")
    assert auth.entrar("ana", nova)
    with pytest.raises(auth.ErroRegra):
        auth.recuperar_admin("ninguem")


def test_validacao_e_usuario_repetido(admin):
    novo_usuario(admin)
    with pytest.raises(auth.ErroRegra, match="Já existe"):
        auth.criar_usuario(admin["id"], "Outra", "BIA", "x@exemplo.com")
    for nome, usuario, email in [("", "cadu", "c@e.com"), ("Cadu", "c d", "c@e.com"),
                                 ("Cadu", "cadu", "sem-arroba")]:
        with pytest.raises(auth.ErroRegra):
            auth.criar_usuario(admin["id"], nome, usuario, email)


def test_promover_rebaixar_excluir(admin):
    bia, _ = novo_usuario(admin)
    with pytest.raises(auth.ErroRegra, match="último administrador"):
        auth.mudar_tipo(admin["id"], admin["id"], "comum")
    with pytest.raises(auth.ErroRegra, match="si mesmo"):
        auth.excluir_usuario(admin["id"], admin["id"])
    with pytest.raises(auth.ErroRegra, match="Somente um administrador"):
        auth.criar_usuario(bia, "X Y", "xyz", "x@exemplo.com")
    auth.mudar_tipo(admin["id"], bia, "admin")
    auth.mudar_tipo(bia, admin["id"], "comum")  # agora há outro admin
    auth.mudar_tipo(bia, admin["id"], "admin")
    auth.excluir_usuario(admin["id"], bia)
    assert [u["usuario"] for u in auth.listar_usuarios()] == ["ana"]
    assert not banco.consultar("SELECT * FROM carteira WHERE usuario_id = ?", (bia,))


def test_carteira(admin):
    codigos = lambda: [c for c, _ in auth.listar_carteira(admin["id"])]
    assert codigos() == ["PETR4", "ITUB4", "VALE3"]
    auth.adicionar_acao(admin["id"], "WEGE3", "WEG")
    with pytest.raises(auth.ErroRegra, match="já está"):
        auth.adicionar_acao(admin["id"], "WEGE3", "WEG")
    auth.remover_acao(admin["id"], "ITUB4")
    assert codigos() == ["PETR4", "VALE3", "WEGE3"]


def test_resumo_e_csv():
    from paginas.acoes import _csv, _resumo

    serie = pd.Series([10.0, 12.5, 11.0], index=pd.bdate_range("2026-01-02", periods=3))
    linhas = _csv(_resumo({"Petrobras (PETR4)": serie})).decode("utf-8-sig").splitlines()
    assert linhas[0].startswith("Ação;Preço inicial (R$);Preço atual (R$)")
    assert linhas[1] == "Petrobras (PETR4);10,00;11,00;10,00;12,50;10,00"


def test_codigos():
    assert cotacoes.normalizar_codigo(" wege3.sa ") == "WEGE3"
    assert cotacoes.normalizar_codigo("B3SA3") == "B3SA3"
    for ruim in ["", "PETR", "PETR4; DROP", "../x"]:
        with pytest.raises(cotacoes.CodigoInvalido):
            cotacoes.normalizar_codigo(ruim)


def test_periodos():
    datas = pd.bdate_range("2023-01-02", "2026-12-11")
    serie = pd.Series(range(len(datas)), index=datas)
    inicios = {p: cotacoes.recortar(serie, p).index[0] for p in cotacoes.PERIODOS}
    assert inicios["1 mês"] == pd.Timestamp("2026-11-11")
    assert inicios["No ano"] == pd.Timestamp("2026-01-01")
    assert inicios["1 ano"] == pd.Timestamp("2025-12-11")
    assert inicios["Máximo"] == datas[0]


def test_codigo_inexistente_e_yahoo_fora_do_ar(yahoo):
    with pytest.raises(cotacoes.CodigoInexistente):
        cotacoes.historico("XXXX9")
    yahoo.fora_do_ar = True
    with pytest.raises(cotacoes.YahooIndisponivel):
        cotacoes.historico("PETR4")
    # A falha não fica guardada: quando o Yahoo volta, funciona
    yahoo.fora_do_ar = False
    assert len(cotacoes.historico("PETR4")[0]) == 600


def test_bloqueio_por_endereco(admin):
    # Muitos nomes diferentes, sempre do mesmo endereço
    for i in range(auth.MAX_FALHAS_ORIGEM - 1):
        with pytest.raises(auth.ErroRegra, match="incorretos"):
            auth.entrar(f"nome{i}", "errada-errada", "203.0.113.7")
    with pytest.raises(auth.ErroRegra, match="15 minutos"):
        auth.entrar("outro", "errada-errada", "203.0.113.7")
    # Nem a senha certa entra por esse endereço; por outro, sim
    with pytest.raises(auth.ErroRegra, match="15 minutos"):
        auth.entrar("ana", admin["senha"], "203.0.113.7")
    assert auth.entrar("ana", admin["senha"], "198.51.100.1")
    # O endereço não fica legível no banco
    assert "203.0.113.7" not in str([tuple(l) for l in banco.consultar(
        "SELECT * FROM tentativas_origem")])
    # Passado o prazo, volta a funcionar
    with banco.transacao() as conexao:
        conexao.execute("UPDATE tentativas_origem SET desde = 0, bloqueado_ate = 0")
    assert auth.entrar("ana", admin["senha"], "203.0.113.7")


def test_pasta_de_dados_no_servidor(monkeypatch, tmp_path):
    monkeypatch.delenv("APP_PASTA_DADOS")
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "teste")
    monkeypatch.delenv("RAILWAY_VOLUME_MOUNT_PATH", raising=False)
    # Sem disco permanente, o app se recusa a gravar
    assert banco.falta_disco()
    with pytest.raises(RuntimeError):
        banco.pasta_dados()
    monkeypatch.setenv("RAILWAY_VOLUME_MOUNT_PATH", str(tmp_path / "disco"))
    assert banco.pasta_dados() == tmp_path / "disco"
