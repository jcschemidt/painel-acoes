#!/bin/bash
# Abre o Painel de Ações. No Finder, dê dois cliques neste arquivo.
cd "$(dirname "$0")" || exit 1

parar_com_aviso() {
  echo
  echo "$1"
  read -r -p "Aperte Enter para fechar."
  exit 1
}

if [ ! -x .venv/bin/python ]; then
  echo "Primeira vez: preparando o app (pode levar alguns minutos)..."
  python3 -m venv .venv || parar_com_aviso "Não consegui preparar o Python."
fi

if ! .venv/bin/python -c "import streamlit, yfinance, pandas, plotly, bcrypt, anthropic" 2>/dev/null; then
  echo "Instalando o que falta..."
  .venv/bin/python -m pip install --only-binary=:all: -r requirements.txt \
    || .venv/bin/python -m pip install -r requirements.txt \
    || parar_com_aviso "A instalação falhou. Confira sua internet e tente de novo."
fi

echo "Abrindo o app no navegador. Para encerrar, feche esta janela."
.venv/bin/python -m streamlit run app.py || parar_com_aviso "O app parou com um problema."
