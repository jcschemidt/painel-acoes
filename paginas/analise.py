"""Botão "Análise do Dia" e a janela em que o texto da IA aparece."""

import datetime as dt
import itertools
import logging

import streamlit as st

from nucleo import agente, autenticacao, cotacoes, resumo


def _na_tela(texto: str) -> str:
    """Sem isto, dois "R$" no mesmo parágrafo virariam uma fórmula matemática."""
    return texto.replace("$", "\\$")


def _mostrar_erro(erro: agente.ErroIA, administrador: bool) -> None:
    st.error(erro.mensagem, icon=":material/info:")
    if not administrador:
        st.markdown("Se continuar, avise o administrador do site.")
    elif erro.dica_admin:
        st.markdown(f"**O que fazer:** {erro.dica_admin}")


def _cabecalho(periodo: str, inicio, fim, sem_dados: list):
    """Mostra o período e devolve o lugar onde vai a hora da análise."""
    st.caption(f"Período: {periodo} · de {inicio:%d/%m/%Y} a {fim:%d/%m/%Y}")
    linha_da_hora = st.empty()
    if sem_dados:
        st.warning(
            f"Ficaram de fora desta análise, por falta de dados: {', '.join(sem_dados)}.",
            icon=":material/search_off:",
        )
    return linha_da_hora


def _conteudo(periodo: str) -> None:
    usuario = autenticacao.usuario_da_sessao(st.session_state.get("token"), renovar=False)
    if not usuario:
        st.rerun()

    with st.spinner("Preparando os números da sua carteira..."):
        com_dados, sem_dados = resumo.coletar(
            autenticacao.listar_carteira(usuario["id"]), periodo
        )
    if not com_dados:
        st.error(
            "Não consegui os dados de nenhuma ação da sua carteira agora. "
            "Tente de novo em alguns minutos.",
            icon=":material/cloud_off:",
        )
        return

    inicio, fim = resumo.intervalo(com_dados)
    identificacao = (
        usuario["id"], periodo, tuple(codigo for codigo, _, _ in com_dados), tuple(sem_dados)
    )
    linha_da_hora = _cabecalho(periodo, inicio, fim, sem_dados)
    pronta = agente.guardada(identificacao)
    if pronta:
        linha_da_hora.caption(f"Análise gerada às {pronta['hora']}")
        st.markdown(_na_tela(pronta["texto"]))
        return

    agora = dt.datetime.now(cotacoes.FUSO)
    hora = f"{agora:%H:%M}"
    # Só o primeiro nome vai para a IA
    primeiro_nome = (usuario["nome"].split() or ["visitante"])[0]
    pedacos = []

    def receber():
        for pedaco in agente.escrever(
            resumo.pedido(primeiro_nome, periodo, com_dados, sem_dados, agora.date())
        ):
            pedacos.append(pedaco)
            yield _na_tela(pedaco)

    try:
        texto = receber()
        with st.spinner("A inteligência artificial está lendo os números..."):
            primeiro = next(texto, "")
        # A hora só aparece quando a IA começa de fato a escrever
        linha_da_hora.caption(f"Análise gerada às {hora}")
        st.write_stream(itertools.chain([primeiro], texto))
    except agente.ErroIA as erro:
        _mostrar_erro(erro, usuario["tipo"] == "admin")
    else:
        agente.guardar(identificacao, "".join(pedacos), hora)


@st.dialog("Análise do Dia", width="large")
def _janela(periodo: str) -> None:
    # Em telas pequenas a janela rolava sozinha até o botão "Fechar", e a pessoa começava
    # a ler pelo fim. Este marcador invisível no topo recebe o foco no lugar do botão
    st.html('<div tabindex="-1" data-autofocus></div>')
    corpo = st.container()
    # O botão é criado antes do texto para funcionar mesmo enquanto a IA escreve,
    # mas aparece embaixo dele
    if st.button("Fechar", key="fechar_analise"):
        st.rerun()
    with corpo:
        try:
            _conteudo(periodo)
        except Exception:
            logging.getLogger("painel").exception("Erro na Análise do Dia")
            st.error("Algo deu errado ao preparar a análise. Feche e tente de novo.",
                     icon=":material/error:")


def mostrar(periodo: str) -> None:
    with st.container(key="analise_do_dia"):
        if st.button("Análise do Dia", type="primary", icon=":material/auto_awesome:"):
            _janela(periodo)
