"""Minha conta e a troca obrigatória da senha temporária."""

import streamlit as st

from nucleo import autenticacao, interface

DICA = f"Pelo menos {autenticacao.TAMANHO_MINIMO_SENHA} caracteres."


def trocar_senha_obrigatoria() -> None:
    _, meio, _ = st.columns([1, 1.4, 1])
    with meio:
        st.title("Crie a sua senha")
        st.info(
            "Você entrou com uma senha temporária. Crie uma senha nova para "
            "começar a usar o app."
        )
        with st.form("senha_obrigatoria"):
            nova = st.text_input("Nova senha", type="password", help=DICA,
                                 autocomplete="new-password")
            confirmacao = st.text_input("Repita a nova senha", type="password",
                                        autocomplete="new-password")
            enviar = st.form_submit_button("Salvar e continuar", type="primary")
        if enviar:
            try:
                autenticacao.trocar_senha(st.session_state["token"], None, nova, confirmacao)
            except autenticacao.ErroRegra as erro:
                st.error(str(erro))
            else:
                interface.avisar("Senha criada. Bem-vindo ao Painel de Ações!")
                st.rerun()


def mostrar() -> None:
    usuario = st.session_state["usuario"]
    st.title("Minha conta")

    with st.container(border=True):
        dados = {
            "Nome completo": usuario["nome"],
            "Nome de usuário": usuario["usuario"],
            "E-mail": usuario["email"],
            "Tipo": autenticacao.NOMES_TIPO[usuario["tipo"]],
        }
        for rotulo, valor in dados.items():
            st.markdown(f"**{rotulo}:** {interface.texto_seguro(valor)}")

    st.subheader("Trocar senha")
    with st.form("trocar_senha", clear_on_submit=True):
        atual = st.text_input("Senha atual", type="password", autocomplete="current-password")
        nova = st.text_input("Nova senha", type="password", help=DICA,
                             autocomplete="new-password")
        confirmacao = st.text_input("Repita a nova senha", type="password",
                                    autocomplete="new-password")
        enviar = st.form_submit_button("Trocar senha", type="primary")
    if enviar:
        try:
            autenticacao.trocar_senha(st.session_state["token"], atual, nova, confirmacao)
        except autenticacao.ErroRegra as erro:
            st.error(str(erro))
        else:
            st.success("Senha trocada com sucesso.")
