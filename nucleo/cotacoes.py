"""Busca de cotações no Yahoo Finance."""

import datetime as dt
import logging
import re
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
import yfinance as yf

VALIDADE_CACHE = 15 * 60  # segundos
FUSO = ZoneInfo("America/Sao_Paulo")

# Períodos dos botões -> quanto voltar a partir do último pregão
PERIODOS = {
    "1 mês": pd.DateOffset(months=1),
    "3 meses": pd.DateOffset(months=3),
    "6 meses": pd.DateOffset(months=6),
    "No ano": None,
    "1 ano": pd.DateOffset(years=1),
    "Máximo": None,
}


class CodigoInvalido(Exception):
    """O texto digitado não tem cara de código da B3."""


class CodigoInexistente(Exception):
    """O Yahoo está respondendo, mas não conhece esse código."""


class YahooIndisponivel(Exception):
    """Sem internet, Yahoo fora do ar ou limitando os pedidos."""


def normalizar_codigo(texto: str) -> str:
    """Transforma ' wege3.sa ' em 'WEGE3'."""
    codigo = texto.strip().upper().removesuffix(".SA")
    if not re.fullmatch(r"[A-Z][A-Z0-9]{3}[0-9]{1,2}", codigo):
        raise CodigoInvalido(codigo)
    return codigo


def _baixar(simbolo: str, periodo: str) -> pd.Series:
    """Preços de fechamento ajustados de um símbolo. Vazio se não houver nada."""
    dados = yf.Ticker(simbolo).history(period=periodo, auto_adjust=True, timeout=15)
    if dados is None or dados.empty or "Close" not in dados:
        return pd.Series(dtype=float)
    serie = dados["Close"].dropna()
    serie = serie[serie > 0]
    if len(serie):
        datas = pd.DatetimeIndex(serie.index)
        if datas.tz is not None:
            datas = datas.tz_localize(None)
        serie.index = datas.normalize()
    return serie


def yahoo_responde() -> bool:
    """Testa o Yahoo com o índice Bovespa, que sempre existe."""
    try:
        return not _baixar("^BVSP", "5d").empty
    except Exception as erro:
        logging.getLogger("painel").warning("Yahoo sem resposta: %r", erro)
        return False


# Só respostas boas ficam guardadas: quando há erro, o cache não grava nada
@st.cache_data(ttl=VALIDADE_CACHE, show_spinner=False)
def historico(codigo: str):
    """Devolve (série de preços de todo o período, horário da consulta)."""
    try:
        serie = _baixar(f"{codigo}.SA", "max")
    except Exception as erro:
        logging.getLogger("painel").warning("Falha ao consultar %s: %r", codigo, erro)
        serie = pd.Series(dtype=float)
    if serie.empty:
        if yahoo_responde():
            raise CodigoInexistente(codigo)
        raise YahooIndisponivel(codigo)
    return serie, dt.datetime.now(FUSO)


def nome_da_empresa(codigo: str) -> str:
    """Nome curto para exibir. Se o Yahoo não informar, usa o próprio código."""
    try:
        dados = yf.Ticker(f"{codigo}.SA").get_history_metadata()
        nome = dados.get("longName") or dados.get("shortName") or codigo
    except Exception:
        return codigo
    nome = re.sub(r"\s+", " ", str(nome)).strip()
    nome = re.sub(r"\s*S\.?[/\.]?A\.?$", "", nome).strip(" ,.-")
    return (nome[:40].strip() or codigo)


def recortar(serie: pd.Series, periodo: str) -> pd.Series:
    """Fica só com o trecho do período escolhido."""
    if serie.empty or periodo == "Máximo":
        return serie
    ultimo = serie.index[-1]
    if periodo == "No ano":
        inicio = pd.Timestamp(year=ultimo.year, month=1, day=1)
    else:
        inicio = ultimo - PERIODOS[periodo]
    return serie[serie.index >= inicio]
