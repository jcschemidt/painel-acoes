"""Conversa com a inteligência artificial da Anthropic.

A chave vem da variável ANTHROPIC_API_KEY (no Railway) ou do arquivo
.streamlit/secrets.toml (no computador). Ela nunca é escrita no código nem nos registros.
"""

import logging
import os
import threading
import time

import anthropic
import streamlit as st

from nucleo import banco

# O modelo mais barato da Anthropic (conferido em 12/12/2026)
MODELO = "claude-haiku-5-5"
# "low": a IA pensa pouco antes de escrever, o que é mais rápido e barato
ESFORCO = "low"
MAX_TOKENS = 4000  # teto de segurança: inclui o "pensamento" e o texto
TEMPO_LIMITE = 60  # segundos
VALIDADE_ANALISE = 15 * 60  # segundos

ARQUIVO_INSTRUCOES = banco.RAIZ / "instrucoes_agente.md"


class ErroIA(Exception):
    """Falha explicada para a pessoa. dica_admin diz o que o administrador deve fazer."""

    def __init__(self, mensagem: str, dica_admin: str = ""):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.dica_admin = dica_admin


def _registro() -> logging.Logger:
    return logging.getLogger("painel")


def chave() -> str:
    valor = os.environ.get("ANTHROPIC_API_KEY", "")
    if not valor:
        try:
            valor = st.secrets.get("ANTHROPIC_API_KEY", "")
        except Exception:  # computador ou servidor sem secrets.toml
            valor = ""
    return str(valor).strip()


def instrucoes() -> str:
    return ARQUIVO_INSTRUCOES.read_text(encoding="utf-8").strip()


def alcancavel() -> bool:
    """O servidor consegue chegar até a Anthropic? (não usa a chave nem gasta nada)"""
    try:
        anthropic.Anthropic(api_key="conferencia", max_retries=0, timeout=10).models.list()
    except anthropic.APIConnectionError as erro:
        _registro().warning("Anthropic sem resposta: %r", erro.__cause__ or erro)
        return False
    except anthropic.APIError:
        return True  # respondeu (recusando a chave falsa): o caminho está aberto
    return True


# ------------------------------------------------------------------ erros

SEM_CHAVE = ErroIA(
    "A análise com inteligência artificial ainda não foi ligada: falta a chave de acesso.",
    "No Railway, abra o serviço, vá em **Variables**, crie `ANTHROPIC_API_KEY` com a "
    "chave e clique em **Deploy**.",
)


def traduzir(erro: Exception) -> ErroIA:
    """Transforma um erro técnico em uma explicação com o próximo passo."""
    status = getattr(erro, "status_code", None)
    corpo = getattr(erro, "body", None)
    detalhe = corpo.get("error", {}) if isinstance(corpo, dict) else {}
    tipo = detalhe.get("type", "") if isinstance(detalhe, dict) else ""
    texto = str(erro).lower()

    if status in (401, 403) or tipo in ("authentication_error", "permission_error"):
        return ErroIA(
            "A chave de acesso da inteligência artificial não foi aceita.",
            "Confira no Railway se `ANTHROPIC_API_KEY` foi copiada inteira, sem espaços, "
            "e se a chave não foi apagada ou venceu no site da Anthropic.",
        )
    if status == 402 or tipo == "billing_error" or "credit balance" in texto:
        return ErroIA(
            "O crédito da inteligência artificial acabou ou há um problema no pagamento.",
            "Entre em platform.claude.com, abra **Billing** e confira o saldo.",
        )
    if "spend limit" in texto or "usage limit" in texto:
        return ErroIA(
            "O limite de gastos da inteligência artificial foi atingido.",
            "Em platform.claude.com, confira o limite de gastos da conta.",
        )
    if status == 429 or tipo == "rate_limit_error":
        return ErroIA(
            "Muitos pedidos à inteligência artificial agora. Aguarde um minuto e tente "
            "de novo.",
            "Se continuar, confira os limites da conta em platform.claude.com.",
        )
    if isinstance(erro, anthropic.APIConnectionError):
        return ErroIA(
            "Não consegui falar com a inteligência artificial. Tente de novo em alguns "
            "minutos.",
            "Se continuar, o servidor pode estar bloqueando a conexão: veja `railway logs`.",
        )
    if (status or 0) >= 500 or tipo in ("overloaded_error", "api_error"):
        return ErroIA(
            "A inteligência artificial está fora do ar ou sobrecarregada. Tente de novo "
            "em alguns minutos."
        )
    return ErroIA(
        "Não consegui gerar a análise agora. Tente de novo em alguns minutos.",
        "Veja o motivo nos registros do servidor (`railway logs`).",
    )


# ------------------------------------------------------------------ análise

def escrever(pedido: str):
    """Entrega o texto em pedaços, conforme a IA escreve. Falhas viram ErroIA."""
    segredo = chave()
    if not segredo:
        raise SEM_CHAVE
    escreveu = False
    try:
        cliente = anthropic.Anthropic(api_key=segredo, timeout=TEMPO_LIMITE, max_retries=2)
        with cliente.messages.stream(
            model=MODELO,
            max_tokens=MAX_TOKENS,
            output_config={"effort": ESFORCO},
            system=instrucoes(),
            messages=[{"role": "user", "content": pedido}],
        ) as fluxo:
            for pedaco in fluxo.text_stream:
                escreveu = escreveu or bool(pedaco.strip())
                yield pedaco
            final = fluxo.get_final_message()
    except Exception as erro:
        _registro().warning("Falha na IA: %s %s", type(erro).__name__, erro)
        raise traduzir(erro) from None

    _registro().info(
        "Análise gerada: %s tokens enviados, %s recebidos (%s)",
        final.usage.input_tokens, final.usage.output_tokens, final.stop_reason,
    )
    if final.stop_reason == "refusal":
        raise ErroIA("A inteligência artificial preferiu não responder desta vez. "
                     "Tente outro período.")
    if final.stop_reason == "max_tokens":
        raise ErroIA("A análise ficou incompleta. Tente de novo.")
    if not escreveu:
        raise ErroIA("A inteligência artificial não devolveu texto. Tente de novo.")


# ------------------------------------------------------------------ reaproveitamento

_guardadas: dict = {}
_trava = threading.Lock()


def guardada(identificacao: tuple):
    """A análise feita há menos de 15 minutos para o mesmo pedido, ou None."""
    with _trava:
        item = _guardadas.get(identificacao)
    if item and time.time() - item["quando"] < VALIDADE_ANALISE:
        return item
    return None


def guardar(identificacao: tuple, texto: str, hora: str) -> None:
    agora = time.time()
    with _trava:
        for antiga, item in list(_guardadas.items()):
            if agora - item["quando"] >= VALIDADE_ANALISE:
                del _guardadas[antiga]
        _guardadas[identificacao] = {"texto": texto, "hora": hora, "quando": agora}


def esquecer_tudo() -> None:
    with _trava:
        _guardadas.clear()
