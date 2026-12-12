"""Preparação dos testes: banco temporário e Yahoo Finance de mentira."""

import os
import secrets
import sys
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from nucleo import autenticacao, banco, cotacoes  # noqa: E402

CODIGOS_QUE_EXISTEM = {"PETR4.SA", "ITUB4.SA", "VALE3.SA", "WEGE3.SA", "^BVSP"}


class YahooFalso:
    """Imita cotacoes._baixar. Mude fora_do_ar para simular uma queda."""

    fora_do_ar = False

    def __call__(self, simbolo, periodo):
        if self.fora_do_ar:
            raise ConnectionError("sem internet")
        if simbolo not in CODIGOS_QUE_EXISTEM:
            return pd.Series(dtype=float)
        datas = pd.bdate_range(end="2026-12-11", periods=600)
        return pd.Series([20 + i * 0.01 for i in range(len(datas))], index=datas)


@pytest.fixture
def yahoo(monkeypatch):
    falso = YahooFalso()
    monkeypatch.setattr(cotacoes, "_baixar", falso)
    monkeypatch.setattr(cotacoes, "nome_da_empresa", lambda codigo: f"Empresa {codigo}")
    st.cache_data.clear()
    yield falso
    st.cache_data.clear()


@pytest.fixture
def senha():
    """Senha sorteada: nenhuma senha fica escrita no código."""
    return secrets.token_urlsafe(12)


@pytest.fixture(autouse=True)
def banco_temporario(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_PASTA_DADOS", str(tmp_path))
    for nome in list(os.environ):
        if nome.startswith("APP_ADMIN_"):
            monkeypatch.delenv(nome)
    banco.criar_tabelas()


@pytest.fixture
def admin(senha):
    """Cria o primeiro administrador e devolve os dados dele."""
    autenticacao.criar_primeiro_admin("Ana Chefe", "ana", "ana@exemplo.com", senha)
    return {"id": autenticacao.listar_usuarios()[0]["id"], "usuario": "ana", "senha": senha}
