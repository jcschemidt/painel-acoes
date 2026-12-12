"""Porta de entrada do app: confere o login e monta o menu."""

import logging
import os
import threading

import streamlit as st

from nucleo import agente, autenticacao, banco, cotacoes, interface
from paginas import acoes, administracao, carteira, conta, entrada

st.set_page_config(page_title="Painel de Ações", page_icon=":material/monitoring:", layout="wide")


def preparar_registro_de_erros() -> None:
    """Erros técnicos vão para erros.log (e para o Railway), nunca para a tela."""
    registro = logging.getLogger("painel")
    registro.setLevel(logging.INFO)  # inclui o consumo de cada análise da IA
    if not registro.handlers:
        destinos = [logging.FileHandler(banco.pasta_dados() / "erros.log", encoding="utf-8")]
        if banco.no_railway():
            destinos.append(logging.StreamHandler())  # aparece em "railway logs"
        for destino in destinos:
            destino.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            registro.addHandler(destino)


@st.cache_resource(show_spinner=False)
def conferir_servicos_no_servidor() -> None:
    """Uma vez por ligada, anota se o Yahoo e a Anthropic respondem ao servidor."""

    def conferir() -> None:
        registro = logging.getLogger("painel")
        if cotacoes.yahoo_responde():
            registro.warning("Conferência do Yahoo: respondeu.")
        else:
            registro.warning("Conferência do Yahoo: NÃO respondeu.")
        if agente.alcancavel():
            registro.warning("Conferência da Anthropic: alcançável.")
        else:
            registro.warning("Conferência da Anthropic: NÃO alcançável.")
        if not agente.chave():
            registro.warning("Conferência da Anthropic: chave não configurada.")

    threading.Thread(target=conferir, daemon=True).start()


def dados_do_primeiro_admin() -> dict:
    """No servidor, lê as variáveis APP_ADMIN_*; no computador, o secrets.toml."""
    if os.environ.get("APP_ADMIN_USUARIO"):
        return {
            "nome": os.environ.get("APP_ADMIN_NOME", "Administrador"),
            "usuario": os.environ["APP_ADMIN_USUARIO"],
            "email": os.environ.get("APP_ADMIN_EMAIL", "admin@exemplo.com"),
            "senha": os.environ.get("APP_ADMIN_SENHA", ""),
        }
    return dict(st.secrets["primeiro_admin"])


def garantir_primeiro_admin() -> None:
    """Se ainda não há ninguém cadastrado, cria o primeiro administrador."""
    if autenticacao.existe_usuario():
        return
    try:
        dados = dados_do_primeiro_admin()
    except Exception as erro:
        dados = None
        if banco.no_railway():
            problema = "Os dados do primeiro administrador ainda não foram preenchidos."
        else:
            logging.getLogger("painel").warning(
                "secrets.toml ausente ou com erro: %s", type(erro).__name__
            )
            problema = "Não consegui ler o arquivo de configuração."
    if dados is not None:
        if not str(dados.get("senha", "")):
            problema = "A senha do primeiro administrador ainda está em branco."
        else:
            try:
                autenticacao.criar_primeiro_admin(
                    str(dados.get("nome", "")),
                    str(dados.get("usuario", "")),
                    str(dados.get("email", "")),
                    str(dados["senha"]),
                )
                return
            except autenticacao.ErroRegra as erro:
                problema = str(erro)

    st.title("Falta um passo: criar o primeiro administrador")
    st.warning(problema)
    if banco.no_railway():
        st.markdown(
            "No Railway, abra o serviço, clique na aba **Variables** e preencha "
            "`APP_ADMIN_NOME`, `APP_ADMIN_USUARIO`, `APP_ADMIN_EMAIL` e `APP_ADMIN_SENHA` "
            "(8 caracteres ou mais). Depois clique em **Deploy** e aguarde o site voltar."
        )
        st.stop()
    st.markdown(
        "1. No VS Code, abra o arquivo `.streamlit/secrets.toml`.\n"
        "2. Preencha `nome`, `usuario`, `email` e `senha` (8 caracteres ou mais), "
        "sempre **entre aspas**.\n"
        "3. Salve o arquivo (`Command + S`).\n"
        "4. Volte aqui e atualize a página (`Command + R` ou `F5`).\n\n"
        "Se o arquivo não existir, copie o `secrets.toml.example` da mesma pasta "
        "e renomeie a cópia para `secrets.toml`."
    )
    st.stop()


def sair() -> None:
    autenticacao.sair(interface.token_atual())
    st.session_state.clear()
    st.session_state["token"] = None
    st.session_state["apagar_cookie"] = True


def rodape_do_menu(usuario: dict) -> None:
    with st.sidebar:
        st.divider()
        st.markdown(f"**{interface.texto_seguro(usuario['nome'])}**")
        st.caption(autenticacao.NOMES_TIPO[usuario["tipo"]])
        st.button("Sair", icon=":material/logout:", on_click=sair, width="stretch")


# Endereços do app. Ficam todos registrados em qualquer situação para que abrir
# um endereço direto nunca mostre a janela "página não encontrada".
ENDERECOS = ["inicio", "carteira", "conta", "administracao"]


def paginas_travadas(funcao, titulo: str) -> list:
    """Quem não pode navegar vê a mesma tela em qualquer endereço."""
    return [
        st.Page(funcao, title=titulo, url_path=endereco, default=endereco == "inicio")
        for endereco in ENDERECOS
    ]


def principal() -> None:
    if banco.falta_disco():
        st.error(
            "O site ainda não tem onde guardar os dados. No Railway, crie um volume "
            "(disco permanente) para este serviço.",
            icon=":material/hard_drive:",
        )
        st.stop()
    preparar_registro_de_erros()
    if banco.no_railway():
        conferir_servicos_no_servidor()
    banco.criar_tabelas()
    interface.aplicar_estilo()
    garantir_primeiro_admin()

    token = interface.token_atual()
    usuario = autenticacao.usuario_da_sessao(token)
    if usuario:
        st.session_state["token"] = token
    elif st.session_state.get("token"):
        # Estava logado nesta aba, mas a sessão acabou
        st.session_state.clear()
        st.session_state["token"] = None
        st.session_state["apagar_cookie"] = True
        st.session_state["sessao_encerrada"] = True
    interface.sincronizar_cookie()

    if not usuario:
        st.navigation(paginas_travadas(entrada.mostrar, "Entrar"), position="hidden").run()
        return

    st.session_state["usuario"] = usuario
    if usuario["senha_temporaria"]:
        pagina = st.navigation(
            paginas_travadas(conta.trocar_senha_obrigatoria, "Criar nova senha"),
            position="hidden",
        )
        with st.sidebar:
            st.markdown("### Painel de Ações")
        rodape_do_menu(usuario)
        pagina.run()
        return

    paginas = [
        st.Page(acoes.mostrar, title="Ações", icon=":material/show_chart:",
                url_path="inicio", default=True),
        st.Page(carteira.mostrar, title="Minha carteira", icon=":material/account_balance_wallet:",
                url_path="carteira"),
        st.Page(conta.mostrar, title="Minha conta", icon=":material/person:", url_path="conta"),
        st.Page(administracao.mostrar, title="Administração", icon=":material/shield_person:",
                url_path="administracao"),
    ]
    pagina = st.navigation(paginas, position="hidden")
    st.session_state["paginas"] = {item.url_path or "inicio": item for item in paginas}
    with st.sidebar:
        st.markdown("### Painel de Ações")
        for item in paginas:
            if item.url_path == "administracao" and usuario["tipo"] != "admin":
                continue
            st.page_link(item)
    rodape_do_menu(usuario)

    # A senha temporária é mostrada uma única vez: some ao sair da Administração
    if pagina.url_path != "administracao":
        st.session_state.pop("senha_gerada", None)
        st.session_state.pop("confirmar", None)
    interface.mostrar_aviso()
    pagina.run()


try:
    principal()
except Exception:
    logging.getLogger("painel").exception("Erro inesperado")
    st.error(
        "Algo deu errado por aqui. Atualize a página (F5). Se continuar, "
        "avise o administrador do site.",
        icon=":material/error:",
    )
