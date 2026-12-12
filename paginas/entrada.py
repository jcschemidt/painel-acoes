"""Tela de entrada (login)."""

import streamlit as st

from nucleo import autenticacao, interface


def mostrar() -> None:
    # Sem login não há menu: esconde a faixa lateral que sobra depois do "Sair"
    st.html(
        "<style>[data-testid='stSidebar'], [data-testid='stExpandSidebarButton']"
        " { display: none; }</style>"
    )
    _, meio, _ = st.columns([1, 1.2, 1])
    with meio:
        st.title(":material/monitoring: Painel de Ações")
        st.caption("Acompanhe a sua carteira na B3. Entre com o seu usuário e senha.")
        if st.session_state.get("sessao_encerrada"):
            st.info("Sua sessão terminou. Entre de novo.")

        with st.form("entrar"):
            usuario = st.text_input("Nome de usuário", autocomplete="username")
            senha = st.text_input("Senha", type="password", autocomplete="current-password")
            enviar = st.form_submit_button("Entrar", type="primary", width="stretch")

        if enviar:
            try:
                token = autenticacao.entrar(usuario, senha, interface.origem_do_pedido())
            except autenticacao.ErroRegra as erro:
                st.error(str(erro))
            else:
                # Começa do zero, sem restos de quem usou esta aba antes
                st.session_state.clear()
                st.session_state["token"] = token
                st.rerun()

        st.caption("Esqueceu a senha? Peça ao administrador para redefinir.")
