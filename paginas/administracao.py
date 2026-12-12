"""Página de administração de usuários (só para administradores)."""

import pandas as pd
import streamlit as st

from nucleo import autenticacao, interface


def _mostrar_senha_gerada() -> None:
    gerada = st.session_state.get("senha_gerada")
    if not gerada:
        return
    with st.container(border=True):
        st.warning(
            f"**Anote agora: esta senha não será mostrada de novo.** "
            f"Senha temporária de **{interface.texto_seguro(gerada['usuario'])}**:",
            icon=":material/key:",
        )
        st.code(gerada["senha"], language=None)
        st.button(
            "Já anotei, esconder",
            on_click=lambda: st.session_state.pop("senha_gerada", None),
        )


def _executar(acao: str, ator: dict, alvo: dict) -> None:
    if acao == "redefinir":
        senha = autenticacao.redefinir_senha(ator["id"], alvo["id"])
        st.session_state["senha_gerada"] = {"usuario": alvo["usuario"], "senha": senha}
    elif acao == "excluir":
        autenticacao.excluir_usuario(ator["id"], alvo["id"])
        interface.avisar(f"Usuário “{alvo['usuario']}” excluído.")
    else:
        novo_tipo = "admin" if acao == "promover" else "comum"
        autenticacao.mudar_tipo(ator["id"], alvo["id"], novo_tipo)
        interface.avisar(
            f"“{alvo['usuario']}” agora é {autenticacao.NOMES_TIPO[novo_tipo].lower()}."
        )


PERGUNTAS = {
    "redefinir": "Gerar uma senha temporária nova para “{}”? A senha atual deixa de funcionar.",
    "excluir": "Excluir “{}” e a carteira dessa pessoa? Não dá para desfazer.",
    "promover": "Tornar “{}” administrador? Essa pessoa poderá gerenciar todos os usuários.",
    "rebaixar": "Tornar “{}” um usuário comum?",
}


def _pedir(acao: str, alvo_id: int) -> None:
    st.session_state["confirmar"] = (acao, alvo_id)


def _cancelar() -> None:
    st.session_state.pop("confirmar", None)


def _confirmado(acao: str, ator: dict, alvo: dict) -> None:
    _cancelar()
    try:
        _executar(acao, ator, alvo)
    except autenticacao.ErroRegra as erro:
        st.session_state["erro_admin"] = str(erro)


def _confirmacao(ator: dict, alvo: dict) -> None:
    """Quadro "tem certeza?" para a ação que acabou de ser pedida."""
    pedido = st.session_state.get("confirmar")
    if not pedido or pedido[1] != alvo["id"]:
        return
    acao = pedido[0]
    with st.container(border=True):
        st.markdown(PERGUNTAS[acao].format(interface.texto_seguro(alvo["usuario"])))
        sim, nao = st.columns(2)
        sim.button("Sim, confirmar", type="primary", key="confirmar_sim",
                   on_click=_confirmado, args=(acao, ator, alvo), width="stretch")
        nao.button("Cancelar", key="confirmar_nao", on_click=_cancelar, width="stretch")


def _tabela(usuarios: list) -> None:
    tabela = pd.DataFrame(
        {
            "Nome completo": [interface.texto_seguro(u["nome"]) for u in usuarios],
            "Nome de usuário": [interface.texto_seguro(u["usuario"]) for u in usuarios],
            "E-mail": [interface.texto_seguro(u["email"]) for u in usuarios],
            "Tipo": [autenticacao.NOMES_TIPO[u["tipo"]] for u in usuarios],
        }
    )
    tabela.index = range(1, len(tabela) + 1)
    st.table(tabela)


def _criar(ator: dict) -> None:
    st.subheader("Criar usuário")
    # Mudar o número da "versão" do formulário faz os campos voltarem em branco
    versao = st.session_state.get("versao_formulario", 0)
    with st.form(f"criar_usuario_{versao}"):
        nome = st.text_input("Nome completo", key=f"novo_nome_{versao}")
        usuario = st.text_input("Nome de usuário", key=f"novo_usuario_{versao}",
                                help="Ex.: maria.silva (sem espaços)")
        email = st.text_input("E-mail", key=f"novo_email_{versao}")
        enviar = st.form_submit_button("Criar usuário", type="primary",
                                       icon=":material/person_add:")
    if enviar:
        try:
            senha = autenticacao.criar_usuario(ator["id"], nome, usuario, email)
        except autenticacao.ErroRegra as erro:
            st.error(str(erro))
        else:
            st.session_state["senha_gerada"] = {
                "usuario": usuario.strip().lower(),
                "senha": senha,
            }
            st.session_state["versao_formulario"] = versao + 1
            st.rerun()


def _gerenciar(ator: dict, usuarios: list) -> None:
    st.subheader("Gerenciar um usuário")
    por_id = {u["id"]: u for u in usuarios}
    escolhido = st.selectbox(
        "Usuário",
        list(por_id),
        format_func=lambda i: f"{por_id[i]['nome']} ({por_id[i]['usuario']})",
        index=None,
        placeholder="Escolha um usuário",
        key="usuario_escolhido",
    )
    if escolhido not in por_id:
        return

    alvo = por_id[escolhido]
    eu_mesmo = alvo["id"] == ator["id"]
    ultimo_admin = alvo["tipo"] == "admin" and sum(u["tipo"] == "admin" for u in usuarios) == 1

    st.button("Redefinir senha", icon=":material/lock_reset:", disabled=eu_mesmo,
                     on_click=_pedir, args=("redefinir", alvo["id"]), width="stretch")
    if alvo["tipo"] == "comum":
        st.button("Promover a administrador", icon=":material/arrow_upward:",
                    on_click=_pedir, args=("promover", alvo["id"]), width="stretch")
    else:
        st.button("Rebaixar a comum", icon=":material/arrow_downward:", disabled=ultimo_admin,
                    on_click=_pedir, args=("rebaixar", alvo["id"]), width="stretch")
    st.button("Excluir usuário", icon=":material/delete:", disabled=eu_mesmo,
                   on_click=_pedir, args=("excluir", alvo["id"]), width="stretch")
    _confirmacao(ator, alvo)

    if eu_mesmo:
        st.caption(
            "Este é você: não dá para se excluir, e a sua senha se troca em “Minha conta”."
        )
    if ultimo_admin:
        st.caption("Este é o último administrador: não dá para rebaixar.")


def mostrar() -> None:
    ator = st.session_state["usuario"]
    # Quem não é administrador (ou acabou de deixar de ser) volta para "Ações"
    if ator["tipo"] != "admin":
        st.switch_page(st.session_state["paginas"]["inicio"])
    st.title("Administração")

    erro = st.session_state.pop("erro_admin", None)
    if erro:
        st.error(erro)
    _mostrar_senha_gerada()
    usuarios = autenticacao.listar_usuarios()
    _tabela(usuarios)

    esquerda, direita = st.columns(2, gap="large")
    with esquerda:
        _criar(ator)
    with direita:
        _gerenciar(ator, usuarios)
