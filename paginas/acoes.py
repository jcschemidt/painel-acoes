"""Página "Ações": cards, gráficos e tabela das ações da carteira."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nucleo import autenticacao, cotacoes, interface
from nucleo.interface import numero_br
from paginas import analise

PERIODO_PADRAO = "No ano"


def _buscar(carteira: list):
    """Separa as ações que vieram das que falharam."""
    series, horarios, inexistentes, fora_do_ar = {}, [], [], []
    for codigo, nome in carteira:
        # Se o Yahoo caiu, não insiste em cada ação (cada tentativa demora)
        try:
            serie, horario = cotacoes.historico(codigo)
        except cotacoes.CodigoInexistente:
            inexistentes.append(codigo)
        except cotacoes.YahooIndisponivel:
            fora_do_ar.append(codigo)
        else:
            series[f"{nome} ({codigo})"] = serie
            horarios.append(horario)
    return series, horarios, inexistentes, fora_do_ar


def _cartoes(series: dict) -> None:
    nomes = list(series)
    for inicio in range(0, len(nomes), 3):
        colunas = st.columns(3)
        for coluna, nome in zip(colunas, nomes[inicio : inicio + 3]):
            serie = series[nome]
            variacao = None
            if len(serie) > 1:
                percentual = (serie.iloc[-1] / serie.iloc[-2] - 1) * 100
                variacao = f"{numero_br(percentual, sinal=True)}% no dia"
            coluna.metric(
                interface.texto_seguro(nome),
                f"R$ {numero_br(serie.iloc[-1])}",
                variacao,
                border=True,
                chart_data=[round(float(v), 2) for v in serie.tail(30)],
            )


def _grafico(tabela: pd.DataFrame, periodo: str, eixo_y: str, formato: str) -> go.Figure:
    figura = go.Figure()
    for posicao, nome in enumerate(tabela.columns):
        figura.add_scatter(
            x=tabela.index,
            y=tabela[nome],
            name=nome,
            mode="lines",
            connectgaps=True,
            line={"width": 2, "color": interface.CORES[posicao % len(interface.CORES)]},
            hovertemplate=formato,
        )
    datas = {"Máximo": "%Y", "1 ano": "%m/%Y", "No ano": "%m/%Y", "6 meses": "%m/%Y"}
    figura.update_layout(
        hovermode="x unified",
        separators=",.",
        height=420,
        margin={"l": 10, "r": 10, "t": 10, "b": 10},
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
        showlegend=True,
        yaxis_title=eixo_y,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    # Datas em números: os nomes de meses do gráfico só existem em inglês
    figura.update_xaxes(
        tickformat=datas.get(periodo, "%d/%m"), hoverformat="%d/%m/%Y", showgrid=False
    )
    figura.update_yaxes(gridcolor="#e6e8ec", zeroline=False)
    return figura


def _desenhar_grafico(figura: go.Figure, chave: str) -> None:
    st.plotly_chart(figura, key=chave, config={"displayModeBar": False})


def _resumo(series: dict) -> pd.DataFrame:
    linhas = []
    for nome, serie in series.items():
        linhas.append(
            {
                "Ação": nome,
                "Preço inicial (R$)": serie.iloc[0],
                "Preço atual (R$)": serie.iloc[-1],
                "Retorno no período (%)": (serie.iloc[-1] / serie.iloc[0] - 1) * 100,
                "Máxima (R$)": serie.max(),
                "Mínima (R$)": serie.min(),
            }
        )
    return pd.DataFrame(linhas).set_index("Ação")


def _csv(tabela: pd.DataFrame) -> bytes:
    """CSV no formato que o Excel e o Numbers em português abrem direito."""
    return tabela.to_csv(sep=";", decimal=",", float_format="%.2f").encode("utf-8-sig")


@st.fragment(run_every=cotacoes.VALIDADE_CACHE)  # com a página aberta, atualiza sozinho
def _painel(periodo: str) -> None:
    # Se a pessoa foi excluída ou teve a senha redefinida, volta para o login
    usuario = autenticacao.usuario_da_sessao(st.session_state.get("token"), renovar=False)
    if not usuario:
        st.rerun(scope="app")

    carteira = autenticacao.listar_carteira(usuario["id"])
    with st.spinner("Buscando as cotações no Yahoo Finance..."):
        series, horarios, inexistentes, fora_do_ar = _buscar(carteira)

    if inexistentes:
        st.warning(
            f"O Yahoo Finance não encontrou: {', '.join(inexistentes)}. "
            "Confira o código em “Minha carteira”.",
            icon=":material/search_off:",
        )
    if fora_do_ar:
        st.error(
            f"Não consegui buscar as cotações agora ({', '.join(fora_do_ar)}). "
            "Verifique sua internet ou tente de novo em alguns minutos.",
            icon=":material/cloud_off:",
        )
        st.button("Tentar de novo")
    if not series:
        return

    recortes = {nome: cotacoes.recortar(serie, periodo) for nome, serie in series.items()}
    precos = pd.DataFrame(recortes).sort_index()
    st.caption(
        f"Período: {precos.index[0]:%d/%m/%Y} a {precos.index[-1]:%d/%m/%Y}  ·  "
        f"Atualizado em {min(horarios):%d/%m/%Y às %H:%M}"
    )

    _cartoes(recortes)

    # Com muitas ações o gráfico fica ilegível: a pessoa escolhe até 8
    nos_graficos = list(precos.columns)
    if len(nos_graficos) > len(interface.CORES):
        nos_graficos = st.multiselect(
            "Ações nos gráficos (até 8)",
            nos_graficos,
            default=nos_graficos[: len(interface.CORES)],
            max_selections=len(interface.CORES),
            placeholder="Escolha as ações",
        )

    if nos_graficos:
        with st.container(border=True):
            st.subheader("Preço (R$)")
            _desenhar_grafico(
                _grafico(precos[nos_graficos], periodo, "Preço (R$)", "R$ %{y:,.2f}"),
                "grafico_preco",
            )

        with st.container(border=True):
            st.subheader("Desempenho acumulado (%)")
            st.caption("Todas começam em 0% no início do período (ou na estreia na bolsa).")
            desempenho = (precos[nos_graficos] / precos[nos_graficos].bfill().iloc[0] - 1) * 100
            figura = _grafico(desempenho, periodo, "Retorno (%)", "%{y:,.2f}%")
            figura.add_hline(y=0, line_dash="dot", line_color="gray")
            _desenhar_grafico(figura, "grafico_desempenho")

    st.subheader("Resumo do período")
    resumo = _resumo(recortes)
    st.table(resumo.style.format(numero_br))

    botoes = st.columns([1, 1, 2])
    botoes[0].download_button(
        "Baixar resumo (CSV)",
        _csv(resumo),
        file_name="resumo.csv",
        mime="text/csv",
        icon=":material/download:",
        on_click="ignore",
        width="stretch",
    )
    diarios = precos.copy()
    diarios.index = diarios.index.strftime("%d/%m/%Y")
    diarios.index.name = "Data"
    botoes[1].download_button(
        "Baixar preços diários (CSV)",
        _csv(diarios),
        file_name="precos_diarios.csv",
        mime="text/csv",
        icon=":material/download:",
        on_click="ignore",
        width="stretch",
    )


def _guardar_periodo() -> None:
    # Clicar de novo no botão marcado o desmarcaria: nesse caso, marca de volta
    if st.session_state["botoes_periodo"]:
        st.session_state["periodo"] = st.session_state["botoes_periodo"]
    else:
        st.session_state["botoes_periodo"] = st.session_state["periodo"]


def mostrar() -> None:
    st.title("Ações")
    st.caption(
        "Fonte: Yahoo Finance (dados podem ter ~15 min de atraso). "
        "Preços de fechamento ajustados por dividendos e desdobramentos. "
        "Apenas para consulta, não é recomendação de investimento."
    )
    if not autenticacao.listar_carteira(st.session_state["usuario"]["id"]):
        st.info("Sua carteira está vazia. Adicione uma ação para ver os gráficos.")
        st.page_link(st.session_state["paginas"]["carteira"])
        return

    # A escolha fica guardada mesmo quando a pessoa visita outra página
    st.session_state.setdefault("periodo", PERIODO_PADRAO)
    if "botoes_periodo" not in st.session_state:
        st.session_state["botoes_periodo"] = st.session_state["periodo"]
    st.segmented_control(
        "Período", list(cotacoes.PERIODOS), key="botoes_periodo", on_change=_guardar_periodo
    )
    _painel(st.session_state["periodo"])
    # Fora do _painel: a atualização automática não mexe na janela da análise
    analise.mostrar(st.session_state["periodo"])
