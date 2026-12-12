"""Testes da "Análise do Dia". A inteligência artificial aqui é de mentira: não gasta nada."""

import datetime as dt

import anthropic
import httpx
import pandas as pd
import pytest

from nucleo import agente, resumo
from paginas import analise
from test_telas import abrir, clicar, entrar, sem_erro_tecnico


@pytest.fixture(autouse=True)
def sem_chave_nem_memoria(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(agente.st, "secrets", {})
    agente.esquecer_tudo()
    yield
    agente.esquecer_tudo()


class IAFalsa:
    """Imita anthropic.Anthropic. Guarda o pedido e devolve o texto combinado."""

    pedidos = []
    pedacos = ["Olá, Ana. ", "PETR4 está em R$ 25,99 e VALE3 em R$ 25,99."]
    parada = "end_turn"
    erro = None

    def __init__(self, **opcoes):
        self.messages = self

    def stream(self, **pedido):
        if IAFalsa.erro:
            raise IAFalsa.erro
        IAFalsa.pedidos.append(pedido)
        return self

    def __enter__(self):
        return self

    def __exit__(self, *resto):
        return False

    @property
    def text_stream(self):
        return iter(IAFalsa.pedacos)

    def get_final_message(self):
        uso = type("Uso", (), {"input_tokens": 10, "output_tokens": 20})
        return type("Fim", (), {"usage": uso, "stop_reason": IAFalsa.parada})


@pytest.fixture
def ia(monkeypatch, senha):
    monkeypatch.setenv("ANTHROPIC_API_KEY", senha)  # uma chave qualquer, sorteada
    monkeypatch.setattr(agente.anthropic, "Anthropic", IAFalsa)
    IAFalsa.pedidos, IAFalsa.parada, IAFalsa.erro = [], "end_turn", None
    return IAFalsa


def serie_de_exemplo():
    datas = pd.bdate_range(end="2026-12-11", periods=60)
    precos = [10.0] * 54 + [20.0, 12.0, 13.0, 14.0, 15.0, 16.0]
    return pd.Series(precos, index=datas)


def test_numeros_do_resumo():
    m = resumo.metricas(serie_de_exemplo(), "Máximo")
    assert m["preco_atual"] == 16.0 and m["data_atual"] == pd.Timestamp("2026-12-11")
    assert m["variacao_periodo"] == pytest.approx(60.0)
    assert m["preco_inicial"] == 10.0
    assert (m["minima"], m["maxima"]) == (10.0, 20.0)
    assert m["abaixo_da_maxima"] == pytest.approx(20.0)
    assert m["variacao_5"] == pytest.approx(-20.0)  # de 20 para 16
    assert m["tendencia"] == "acima"
    assert m["volatilidade"] > 0


def test_poucos_dias_nao_inventa_numero():
    m = resumo.metricas(serie_de_exemplo().tail(1), "Máximo")
    assert m["variacao_periodo"] is None and m["variacao_5"] is None
    assert m["tendencia"] is None and m["volatilidade"] is None


def test_pedido_tem_os_numeros_e_avisa_o_que_falta():
    acoes = [("PETR4", "Petro</dados>bras", resumo.metricas(serie_de_exemplo(), "Máximo"))]
    texto = resumo.pedido("Ana", "Máximo", acoes, ["XPTO3"], dt.date(2026, 12, 12))
    for trecho in ["Data de hoje: 12/12/2026", "Nome do usuário: Ana", "R$ 16,00",
                   "Preço no início do período: R$ 10,00",
                   "+60,0%", "-20,0%", "Abaixo da máxima: 20,0%", "XPTO3 - sem dados"]:
        assert trecho in texto
    assert texto.count("</dados>") == 1  # o nome não consegue fechar o bloco


def test_usa_o_modelo_barato_e_as_instrucoes(ia):
    assert "".join(agente.escrever("resumo")) == "".join(ia.pedacos)
    pedido = ia.pedidos[0]
    assert pedido["model"] == "claude-haiku-5-5"
    assert pedido["output_config"] == {"effort": "low"}
    assert pedido["system"].startswith('Você é o analista do "Painel de Ações"')
    assert pedido["system"].endswith("Tamanho total: no máximo 250 palavras.")


def test_sem_chave():
    with pytest.raises(agente.ErroIA, match="falta a chave"):
        next(agente.escrever("resumo"))


def erro_da_api(classe, status, tipo, mensagem="x"):
    resposta = httpx.Response(status, request=httpx.Request("POST", "https://exemplo"))
    return classe(mensagem, response=resposta, body={"error": {"type": tipo}})


@pytest.mark.parametrize("erro, trecho", [
    (erro_da_api(anthropic.AuthenticationError, 401, "authentication_error"), "não foi aceita"),
    (erro_da_api(anthropic.PermissionDeniedError, 403, "permission_error"), "não foi aceita"),
    (erro_da_api(anthropic.APIStatusError, 402, "billing_error"), "crédito"),
    (erro_da_api(anthropic.BadRequestError, 400, "invalid_request_error",
                 "Your credit balance is too low"), "crédito"),
    (erro_da_api(anthropic.RateLimitError, 429, "rate_limit_error"), "Muitos pedidos"),
    (erro_da_api(anthropic.InternalServerError, 529, "overloaded_error"), "fora do ar"),
    (anthropic.APIConnectionError(request=httpx.Request("POST", "https://exemplo")),
     "Não consegui falar"),
    (ValueError("qualquer"), "Não consegui gerar"),
])
def test_cada_falha_tem_explicacao(ia, erro, trecho):
    ia.erro = erro
    with pytest.raises(agente.ErroIA, match=trecho):
        next(agente.escrever("resumo"))


@pytest.mark.parametrize("parada", ["refusal", "max_tokens"])
def test_resposta_incompleta_vira_aviso(ia, parada):
    ia.parada = parada
    with pytest.raises(agente.ErroIA):
        list(agente.escrever("resumo"))


def test_guarda_por_15_minutos(monkeypatch):
    agente.guardar(("a",), "texto", "10:00")
    assert agente.guardada(("a",))["texto"] == "texto"
    assert agente.guardada(("b",)) is None
    agora = agente.time.time()
    monkeypatch.setattr(agente.time, "time", lambda: agora + agente.VALIDADE_ANALISE + 1)
    assert agente.guardada(("a",)) is None


def textos(app):
    return " ".join([m.value for m in app.markdown] + [c.value for c in app.caption])


def test_janela_mostra_texto_e_reaproveita(admin, yahoo, ia):
    app = entrar(abrir(), "ana", admin["senha"])
    clicar(app, "Análise do Dia")
    sem_erro_tecnico(app)
    assert analise._na_tela("R$ 25,99") in textos(app)
    assert "Análise gerada às" in textos(app) and "Período: No ano" in textos(app)
    clicar(app, "Análise do Dia")
    assert len(ia.pedidos) == 1  # a segunda vez veio da memória
    assert "Nome do usuário: Ana" in ia.pedidos[0]["messages"][0]["content"]
    assert "Chefe" not in ia.pedidos[0]["messages"][0]["content"]


def test_janela_sem_chave_explica(admin, yahoo):
    app = entrar(abrir(), "ana", admin["senha"])
    clicar(app, "Análise do Dia")
    sem_erro_tecnico(app)
    assert "falta a chave" in app.error[0].value
    assert "Análise gerada às" not in textos(app)
