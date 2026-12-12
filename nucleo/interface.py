"""Aparência, mensagens e o cookie que mantém a pessoa logada."""

import re

import streamlit as st
import streamlit.components.v1 as components

from nucleo import banco

COOKIE = "painel_acoes_sessao"

# Cores das linhas dos gráficos, em ordem fixa (testadas para daltonismo)
CORES = [
    "#257de0", "#f47230", "#00b894", "#f2a600",
    "#ee7fac", "#008a17", "#6a4ce2", "#ec4647",
]

ESTILO = """
<style>
/* Esconde textos em inglês que o Streamlit mostra sozinho */
[data-testid="InputInstructions"] { display: none; }
[data-testid="stElementToolbar"] { display: none; }
[data-testid="stAppDeployButton"], [data-testid="stMainMenu"] { display: none; }

/* O quadro invisível que grava o cookie não deve ocupar espaço */
[data-testid="stElementContainer"]:has(iframe[height="0"]) { display: none; }

.block-container { padding-top: 3rem; max-width: 1200px; }
[data-testid="stMetric"] { background: #ffffff; }
h1 { letter-spacing: -0.02em; }

/* Botão "Análise do Dia": fixo no canto inferior direito, mesmo rolando a página */
.st-key-analise_do_dia {
    position: fixed; right: 1.25rem; bottom: 1.25rem; z-index: 999;
    width: auto !important;
}
.st-key-analise_do_dia button {
    border-radius: 999px; padding: 0.7rem 1.3rem;
    box-shadow: 0 6px 20px rgba(16, 26, 44, 0.3);
}
/* Sobra no fim da página para o botão não cobrir o conteúdo */
.stMainBlockContainer:has(.st-key-analise_do_dia) { padding-bottom: 6rem; }
</style>
"""


def aplicar_estilo() -> None:
    st.html(ESTILO)


def token_atual():
    """Código de sessão guardado nesta aba ou no cookie do navegador."""
    if "token" in st.session_state:
        return st.session_state["token"]
    return st.context.cookies.get(COOKIE)


def origem_do_pedido() -> str:
    """Endereço de internet de quem está usando. Só existe no servidor."""
    if not banco.no_railway():
        return ""
    return st.context.headers.get("X-Real-Ip", "")


def sincronizar_cookie() -> None:
    """Grava o cookie de quem entrou, ou apaga o de quem saiu."""
    token = st.session_state.get("token")
    if token and re.fullmatch(r"[A-Za-z0-9_-]+", token):
        # A validade de verdade (12 horas sem uso) é conferida no banco
        valor, duracao = token, 30 * 24 * 60 * 60
    elif st.session_state.get("apagar_cookie"):
        valor, duracao = "", 0
    else:
        return
    # Com https, "Secure" impede que o cookie viaje sem proteção
    components.html(
        "<script>const seguro = window.parent.location.protocol === 'https:'"
        " ? '; Secure' : '';"
        "window.parent.document.cookie = "
        f'"{COOKIE}={valor}; Max-Age={duracao}; Path=/; SameSite=Strict" + seguro;</script>',
        height=0,
    )


def avisar(mensagem: str) -> None:
    """Guarda uma mensagem de sucesso para mostrar depois de recarregar a tela."""
    st.session_state["aviso"] = mensagem


def mostrar_aviso() -> None:
    mensagem = st.session_state.pop("aviso", None)
    if mensagem:
        st.success(mensagem, icon=":material/check_circle:")


def texto_seguro(texto: str) -> str:
    """Impede que um nome digitado vire formatação na tela."""
    return re.sub(r"([\\`*_{}\[\]()<>#+\-.!|~:$])", r"\\\1", texto)


def numero_br(valor: float, casas: int = 2, sinal: bool = False) -> str:
    """1234.5 -> '1.234,50'."""
    texto = f"{valor:+,.{casas}f}" if sinal else f"{valor:,.{casas}f}"
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")
