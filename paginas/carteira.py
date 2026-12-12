"""Página "Minha carteira": adicionar e remover ações."""

import streamlit as st

from nucleo import autenticacao, cotacoes, interface


def _adicionar(usuario_id: int, texto: str) -> None:
    try:
        codigo = cotacoes.normalizar_codigo(texto)
    except cotacoes.CodigoInvalido:
        st.error("Digite um código da B3, como WEGE3, BBAS3 ou BOVA11.")
        return
    if codigo in [c for c, _ in autenticacao.listar_carteira(usuario_id)]:
        st.info(f"{codigo} já está na sua carteira.")
        return
    try:
        with st.spinner(f"Conferindo {codigo} no Yahoo Finance..."):
            cotacoes.historico(codigo)  # só entra na carteira se existir
            nome = cotacoes.nome_da_empresa(codigo)
        autenticacao.adicionar_acao(usuario_id, codigo, nome)
    except cotacoes.CodigoInexistente:
        st.error(f"Não encontrei a ação {codigo}. Confira se o código está certo.")
    except cotacoes.YahooIndisponivel:
        st.error(
            "O Yahoo Finance não respondeu agora. Verifique sua internet ou "
            "tente de novo em alguns minutos."
        )
    except autenticacao.ErroRegra as erro:
        st.error(str(erro))
    else:
        interface.avisar(f"{codigo} adicionada à sua carteira.")
        st.rerun()


def _remover(usuario_id: int, codigo: str) -> None:
    autenticacao.remover_acao(usuario_id, codigo)
    interface.avisar(f"{codigo} removida da sua carteira.")


def mostrar() -> None:
    usuario_id = st.session_state["usuario"]["id"]
    st.title("Minha carteira")
    st.caption("As ações que você colocar aqui aparecem na página “Ações”.")

    with st.form("adicionar", clear_on_submit=True):
        texto = st.text_input("Código da ação", placeholder="Ex.: WEGE3 ou BBAS3", max_chars=10)
        enviar = st.form_submit_button("Adicionar", type="primary", icon=":material/add:")
    if enviar:
        _adicionar(usuario_id, texto)

    carteira = autenticacao.listar_carteira(usuario_id)
    st.subheader(f"Ações na carteira ({len(carteira)})")
    if not carteira:
        st.info("Sua carteira está vazia. Adicione a primeira ação acima.")
    for codigo, nome in carteira:
        with st.container(border=True):
            texto_coluna, botao_coluna = st.columns([5, 1], vertical_alignment="center")
            texto_coluna.markdown(f"**{codigo}**  ·  {interface.texto_seguro(nome)}")
            botao_coluna.button(
                "Remover",
                key=f"remover_{codigo}",
                icon=":material/delete:",
                on_click=_remover,
                args=(usuario_id, codigo),
                width="stretch",
            )
