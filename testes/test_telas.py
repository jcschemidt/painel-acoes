"""Testes das telas: o Streamlit roda o app sem navegador e "clica" nos botões."""

from streamlit.testing.v1 import AppTest
from streamlit.util import calc_md5

from conftest import RAIZ
from nucleo import autenticacao as auth


def abrir() -> AppTest:
    return AppTest.from_file(str(RAIZ / "app.py"), default_timeout=60).run()


def rodar(app):
    # Defeito do simulador do Streamlit: ele lê o valor do botão de período
    # letra por letra. Entregar como lista resolve (no app real não acontece).
    for grupo in app.button_group:
        if isinstance(grupo.value, str):
            grupo.set_value([grupo.value])
    return app.run()


def clicar(app, rotulo):
    next(b for b in app.button if b.label == rotulo).click()
    return rodar(app)


def campo(app, rotulo):
    return next(t for t in app.text_input if t.label == rotulo)


def entrar(app, usuario, senha):
    campo(app, "Nome de usuário").input(usuario)
    campo(app, "Senha").input(senha)
    return clicar(app, "Entrar")


def ir(app, endereco):
    app._page_hash = calc_md5(endereco)
    return rodar(app)


def titulos(app):
    return [t.value for t in app.title]


def sem_erro_tecnico(app):
    assert not app.exception, [e.value for e in app.exception]
    assert not any("Algo deu errado" in e.value for e in app.error)


def test_sem_primeiro_admin_explica_o_que_fazer(monkeypatch):
    monkeypatch.setenv("APP_ADMIN_USUARIO", "admin")
    monkeypatch.setenv("APP_ADMIN_SENHA", "")
    app = abrir()
    sem_erro_tecnico(app)
    assert "Falta um passo: criar o primeiro administrador" in titulos(app)
    assert not app.text_input


def test_cria_primeiro_admin_e_entra(monkeypatch, senha, yahoo):
    monkeypatch.setenv("APP_ADMIN_USUARIO", "admin")
    monkeypatch.setenv("APP_ADMIN_SENHA", senha)
    app = entrar(abrir(), "admin", senha)
    sem_erro_tecnico(app)
    assert "Ações" in titulos(app)


def test_sem_login_so_ve_a_entrada(admin):
    app = abrir()
    for endereco in ["carteira", "conta", "administracao"]:
        ir(app, endereco)
        sem_erro_tecnico(app)
        assert [t.label for t in app.text_input] == ["Nome de usuário", "Senha"]
        assert not app.metric and not app.table


def test_senha_errada(admin):
    app = entrar(abrir(), "ana", "errada-errada")
    assert app.error[0].value == "Usuário ou senha incorretos."


def test_acoes_e_periodos(admin, yahoo):
    app = entrar(abrir(), "ana", admin["senha"])
    sem_erro_tecnico(app)
    assert [m.label.split(" ")[0] for m in app.metric] == ["Petrobras", "Itaú", "Vale"]
    assert len(app.table) == 1
    for periodo in ["1 mês", "3 meses", "6 meses", "No ano", "1 ano", "Máximo"]:
        app.button_group[0].set_value([periodo])
        app.run()
        sem_erro_tecnico(app)
        assert app.session_state["periodo"] == periodo
        assert any(c.value.startswith("Período:") for c in app.caption)


def test_yahoo_fora_do_ar(admin, yahoo):
    yahoo.fora_do_ar = True
    app = entrar(abrir(), "ana", admin["senha"])
    sem_erro_tecnico(app)
    assert "Não consegui buscar as cotações" in app.error[0].value
    assert not app.metric


def test_carteira_adiciona_remove_e_fica_salva(admin, yahoo):
    app = ir(entrar(abrir(), "ana", admin["senha"]), "carteira")

    campo(app, "Código da ação").input("xxxx9")
    clicar(app, "Adicionar")
    assert "Não encontrei a ação XXXX9" in app.error[0].value

    campo(app, "Código da ação").input("abc")
    clicar(app, "Adicionar")
    assert "código da B3" in app.error[0].value

    campo(app, "Código da ação").input("wege3")
    clicar(app, "Adicionar")
    sem_erro_tecnico(app)
    assert app.success[0].value == "WEGE3 adicionada à sua carteira."

    next(b for b in app.button if b.key == "remover_ITUB4").click()
    rodar(app)

    outra = entrar(abrir(), "ana", admin["senha"])
    assert [m.label.split(" ")[-1].strip("\\()") for m in outra.metric] == [
        "PETR4", "VALE3", "WEGE3"
    ]


def test_administracao_cria_usuario_e_forca_troca(admin, senha, yahoo):
    app = ir(entrar(abrir(), "ana", admin["senha"]), "administracao")
    sem_erro_tecnico(app)
    campo(app, "Nome completo").input("Bia Silva")
    campo(app, "Nome de usuário").input("bia")
    campo(app, "E-mail").input("bia@exemplo.com")
    clicar(app, "Criar usuário")
    sem_erro_tecnico(app)
    temporaria = app.code[0].value
    assert len(temporaria) == 12

    # Mostrada uma única vez: some ao sair da página
    ir(app, "carteira")
    ir(app, "administracao")
    assert not app.code

    bia = entrar(abrir(), "bia", temporaria)
    assert titulos(bia) == ["Crie a sua senha"]
    for endereco in ["inicio", "carteira", "administracao"]:
        ir(bia, endereco)
        assert titulos(bia) == ["Crie a sua senha"]
    campo(bia, "Nova senha").input(senha)
    campo(bia, "Repita a nova senha").input(senha)
    clicar(bia, "Salvar e continuar")
    sem_erro_tecnico(bia)
    assert "Ações" in titulos(bia)

    # Usuário comum não entra na administração
    ir(bia, "administracao")
    assert titulos(bia) == ["Ações"]
    assert not bia.selectbox


def test_botoes_de_administracao(admin, yahoo):
    auth.criar_usuario(admin["id"], "Bia Silva", "bia", "bia@exemplo.com")
    bia = next(u["id"] for u in auth.listar_usuarios() if u["usuario"] == "bia")
    app = ir(entrar(abrir(), "ana", admin["senha"]), "administracao")

    def escolher(ident):
        app.selectbox(key="usuario_escolhido").set_value(ident)
        rodar(app)

    def botao(rotulo):
        return next(b for b in app.button if b.label == rotulo)

    # Proteções: não se exclui nem rebaixa o último administrador
    escolher(admin["id"])
    assert botao("Excluir usuário").disabled
    assert botao("Rebaixar a comum").disabled

    escolher(bia)
    for rotulo in ["Promover a administrador", "Rebaixar a comum",
                   "Redefinir senha", "Excluir usuário"]:
        clicar(app, rotulo)  # abre a confirmação
        clicar(app, "Sim, confirmar")
        sem_erro_tecnico(app)
        assert bool(app.code) == (rotulo in ["Redefinir senha", "Excluir usuário"])
    assert [u["usuario"] for u in auth.listar_usuarios()] == ["ana"]


def test_cancelar_nao_faz_nada(admin, yahoo):
    auth.criar_usuario(admin["id"], "Bia Silva", "bia", "bia@exemplo.com")
    bia = next(u["id"] for u in auth.listar_usuarios() if u["usuario"] == "bia")
    app = ir(entrar(abrir(), "ana", admin["senha"]), "administracao")
    app.selectbox(key="usuario_escolhido").set_value(bia)
    rodar(app)
    clicar(app, "Excluir usuário")
    clicar(app, "Cancelar")
    assert len(auth.listar_usuarios()) == 2
    assert "Sim, confirmar" not in [b.label for b in app.button]


def test_sair_e_sessao_derrubada(admin, yahoo):
    app = entrar(abrir(), "ana", admin["senha"])
    token = app.session_state["token"]
    clicar(app, "Sair")
    assert [t.label for t in app.text_input] == ["Nome de usuário", "Senha"]
    assert auth.usuario_da_sessao(token) is None

    app = entrar(app, "ana", admin["senha"])
    auth.sair(app.session_state["token"])  # como se o administrador tivesse derrubado
    rodar(app)
    assert app.info[0].value == "Sua sessão terminou. Entre de novo."


def test_trocar_senha_em_minha_conta(admin, senha, yahoo):
    app = ir(entrar(abrir(), "ana", admin["senha"]), "conta")
    nova = senha + "-nova"
    campo(app, "Senha atual").input(admin["senha"])
    campo(app, "Nova senha").input(nova)
    campo(app, "Repita a nova senha").input(nova)
    clicar(app, "Trocar senha")
    sem_erro_tecnico(app)
    assert app.success[0].value == "Senha trocada com sucesso."
    assert auth.entrar("ana", nova)


def test_servidor_sem_disco_avisa(monkeypatch):
    monkeypatch.delenv("APP_PASTA_DADOS")
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "teste")
    monkeypatch.delenv("RAILWAY_VOLUME_MOUNT_PATH", raising=False)
    app = abrir()
    assert "volume" in app.error[0].value
    assert not app.text_input
