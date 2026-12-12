"""Resumo em números de cada ação. A inteligência artificial recebe isto, não os gráficos."""

import datetime as dt

import pandas as pd

from nucleo import cotacoes
from nucleo.interface import numero_br

DIAS_CURTOS = 20
DIAS_LONGOS = 50
PREGOES_POR_ANO = 252


def metricas(serie: pd.Series, periodo: str) -> dict:
    """Calcula os números de uma ação. O que não der para calcular fica None."""
    recorte = cotacoes.recortar(serie, periodo)
    atual = float(serie.iloc[-1])
    retornos = recorte.pct_change().dropna()

    # A tendência e os 5 pregões olham o histórico inteiro, não só o período
    tendencia = None
    if len(serie) >= DIAS_LONGOS:
        curta = serie.tail(DIAS_CURTOS).mean()
        longa = serie.tail(DIAS_LONGOS).mean()
        tendencia = "acima" if curta > longa else "abaixo"

    return {
        "preco_atual": atual,
        "data_atual": serie.index[-1],
        "inicio": recorte.index[0],
        "pregoes": len(recorte),
        "preco_inicial": float(recorte.iloc[0]),
        "variacao_periodo": (atual / recorte.iloc[0] - 1) * 100 if len(recorte) > 1 else None,
        "minima": float(recorte.min()),
        "data_minima": recorte.idxmin(),
        "maxima": float(recorte.max()),
        "data_maxima": recorte.idxmax(),
        "abaixo_da_maxima": (1 - atual / float(recorte.max())) * 100,
        "variacao_5": (atual / serie.iloc[-6] - 1) * 100 if len(serie) >= 6 else None,
        "tendencia": tendencia,
        # Desvio dos retornos diários, convertido para um valor "por ano"
        "volatilidade": (
            float(retornos.std()) * PREGOES_POR_ANO**0.5 * 100 if len(retornos) > 1 else None
        ),
    }


def coletar(carteira: list, periodo: str):
    """Devolve (lista de (código, nome, métricas), lista de códigos sem dados)."""
    com_dados, sem_dados = [], []
    for codigo, nome in carteira:
        try:
            serie, _ = cotacoes.historico(codigo)
        except (cotacoes.CodigoInexistente, cotacoes.YahooIndisponivel):
            sem_dados.append(codigo)
        else:
            com_dados.append((codigo, nome, metricas(serie, periodo)))
    return com_dados, sem_dados


def intervalo(com_dados: list) -> tuple:
    """Primeiro e último dia cobertos pela análise."""
    return (
        min(m["inicio"] for _, _, m in com_dados),
        max(m["data_atual"] for _, _, m in com_dados),
    )


def _limpar(texto: str) -> str:
    """Um nome não pode fechar o bloco de dados nem criar linhas novas."""
    return " ".join(str(texto).replace("<", " ").replace(">", " ").split())


def _percentual(valor, sinal: bool = True) -> str:
    return "não dá para calcular" if valor is None else f"{numero_br(valor, 1, sinal)}%"


def _bloco(codigo: str, nome: str, m: dict) -> str:
    tendencia = (
        f"média de {DIAS_CURTOS} dias {m['tendencia']} da média de {DIAS_LONGOS} dias"
        if m["tendencia"]
        else "poucos dias de dados para calcular"
    )
    return "\n".join(
        [
            f"{codigo} - {_limpar(nome)}",
            f"- Preço atual: R$ {numero_br(m['preco_atual'])} "
            f"(último pregão: {m['data_atual']:%d/%m/%Y})",
            f"- Preço no início do período: R$ {numero_br(m['preco_inicial'])} "
            f"em {m['inicio']:%d/%m/%Y}",
            f"- Variação no período: {_percentual(m['variacao_periodo'])}",
            f"- Mínima do período: R$ {numero_br(m['minima'])} em {m['data_minima']:%d/%m/%Y}",
            f"- Máxima do período: R$ {numero_br(m['maxima'])} em {m['data_maxima']:%d/%m/%Y}",
            f"- Abaixo da máxima: {_percentual(m['abaixo_da_maxima'], sinal=False)}",
            f"- Variação nos últimos 5 pregões: {_percentual(m['variacao_5'])}",
            f"- Tendência: {tendencia}",
            f"- Volatilidade (anualizada): {_percentual(m['volatilidade'], sinal=False)}",
            f"- Dias de negociação no período: {m['pregoes']} "
            f"(desde {m['inicio']:%d/%m/%Y})",
        ]
    )


def pedido(nome_usuario: str, periodo: str, com_dados: list, sem_dados: list,
           hoje: dt.date) -> str:
    """Monta a mensagem enviada à IA."""
    inicio, fim = intervalo(com_dados)
    partes = [
        f"Data de hoje: {hoje:%d/%m/%Y}",
        f"Nome do usuário: {_limpar(nome_usuario)}",
        f"Período analisado: {periodo} (de {inicio:%d/%m/%Y} a {fim:%d/%m/%Y})",
        "",
    ]
    partes += [_bloco(*acao) + "\n" for acao in com_dados]
    partes += [f"{codigo} - sem dados" for codigo in sem_dados]
    return "<dados>\n" + "\n".join(partes).strip() + "\n</dados>"
