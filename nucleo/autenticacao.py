"""Senhas, login, sessões e regras de administração.

Este arquivo não desenha nada na tela: só aplica as regras. Quando uma regra é
descumprida, levanta ErroRegra com uma mensagem pronta para mostrar à pessoa.
"""

import hashlib
import re
import secrets
import sqlite3
import string
import time

import bcrypt

from nucleo import banco

DURACAO_SESSAO = 12 * 60 * 60  # segundos sem uso até precisar entrar de novo
MAX_FALHAS = 5  # senhas erradas seguidas antes do bloqueio
TEMPO_BLOQUEIO = 5 * 60  # segundos
MAX_FALHAS_ORIGEM = 20  # erros vindos do mesmo endereço, somando todos os nomes
JANELA_ORIGEM = 15 * 60  # em quanto tempo eles são somados, e quanto dura o bloqueio
TAMANHO_MINIMO_SENHA = 8

# Ações com que toda carteira nova começa
CARTEIRA_INICIAL = [("PETR4", "Petrobras"), ("ITUB4", "Itaú"), ("VALE3", "Vale")]

NOMES_TIPO = {"admin": "Administrador", "comum": "Comum"}


class ErroRegra(Exception):
    """Algo que a pessoa pode entender e corrigir."""


# ---------------------------------------------------------------- senhas

def _embaralhar(senha: str) -> bytes:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt())


def _confere(senha: str, senha_hash: bytes) -> bool:
    dados = senha.encode()
    if len(dados) > 72:  # o bcrypt não aceita mais que isso
        return False
    return bcrypt.checkpw(dados, senha_hash)


# Usado quando o usuário não existe, para o tempo de resposta ser o mesmo
_HASH_FALSO = _embaralhar(secrets.token_urlsafe(16))


def validar_senha_nova(senha: str) -> None:
    if len(senha) < TAMANHO_MINIMO_SENHA:
        raise ErroRegra(f"A senha precisa ter pelo menos {TAMANHO_MINIMO_SENHA} caracteres.")
    if len(senha.encode()) > 72:
        raise ErroRegra("A senha é longa demais. Use no máximo 70 caracteres.")


def gerar_senha_temporaria() -> str:
    """12 caracteres sorteados, sem letras que se confundem (0/O, 1/l/I)."""
    alfabeto = "".join(c for c in string.ascii_letters + string.digits if c not in "0O1lI")
    return "".join(secrets.choice(alfabeto) for _ in range(12))


def _validar_dados(nome: str, usuario: str, email: str) -> tuple:
    nome, usuario, email = nome.strip(), usuario.strip().lower(), email.strip()
    if not nome:
        raise ErroRegra("Informe o nome completo.")
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", usuario):
        raise ErroRegra(
            "O nome de usuário deve ter de 3 a 30 caracteres: letras sem acento, "
            "números, ponto, traço ou sublinhado. Sem espaços."
        )
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ErroRegra("Informe um e-mail válido, como nome@exemplo.com.")
    return nome, usuario, email


# ---------------------------------------------------------------- usuários

def _inserir_usuario(conexao, nome, usuario, email, senha, tipo, temporaria) -> int:
    try:
        cursor = conexao.execute(
            "INSERT INTO usuarios (nome, usuario, email, senha_hash, tipo, senha_temporaria)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (nome, usuario, email, _embaralhar(senha), tipo, int(temporaria)),
        )
    except sqlite3.IntegrityError:
        raise ErroRegra(f"Já existe um usuário chamado “{usuario}”.") from None
    conexao.executemany(
        "INSERT INTO carteira (usuario_id, codigo, nome) VALUES (?, ?, ?)",
        [(cursor.lastrowid, codigo, nome_acao) for codigo, nome_acao in CARTEIRA_INICIAL],
    )
    return cursor.lastrowid


def existe_usuario() -> bool:
    return bool(banco.consultar("SELECT 1 FROM usuarios LIMIT 1"))


def criar_primeiro_admin(nome: str, usuario: str, email: str, senha: str) -> None:
    """Cria o primeiro administrador. Não faz nada se já houver algum usuário."""
    nome, usuario, email = _validar_dados(nome, usuario, email)
    validar_senha_nova(senha)
    with banco.transacao() as conexao:
        if conexao.execute("SELECT 1 FROM usuarios LIMIT 1").fetchone():
            return
        _inserir_usuario(conexao, nome, usuario, email, senha, "admin", False)


def buscar_usuario(usuario_id: int):
    linhas = banco.consultar("SELECT * FROM usuarios WHERE id = ?", (usuario_id,))
    return dict(linhas[0]) if linhas else None


def listar_usuarios() -> list:
    return [
        dict(linha)
        for linha in banco.consultar(
            "SELECT id, nome, usuario, email, tipo, senha_temporaria FROM usuarios"
            " ORDER BY nome COLLATE NOCASE"
        )
    ]


# ---------------------------------------------------------------- administração

def _exigir_admin(conexao, ator_id: int) -> None:
    linha = conexao.execute("SELECT tipo FROM usuarios WHERE id = ?", (ator_id,)).fetchone()
    if not linha or linha["tipo"] != "admin":
        raise ErroRegra("Somente um administrador pode fazer isso.")


def _alvo(conexao, alvo_id: int):
    linha = conexao.execute("SELECT * FROM usuarios WHERE id = ?", (alvo_id,)).fetchone()
    if not linha:
        raise ErroRegra("Esse usuário não existe mais. Atualize a página.")
    return linha


def _total_admins(conexao) -> int:
    return conexao.execute("SELECT COUNT(*) FROM usuarios WHERE tipo = 'admin'").fetchone()[0]


def criar_usuario(ator_id: int, nome: str, usuario: str, email: str) -> str:
    """Cria um usuário comum e devolve a senha temporária (única vez em texto)."""
    nome, usuario, email = _validar_dados(nome, usuario, email)
    senha = gerar_senha_temporaria()
    with banco.transacao() as conexao:
        _exigir_admin(conexao, ator_id)
        _inserir_usuario(conexao, nome, usuario, email, senha, "comum", True)
    return senha


def _aplicar_senha_temporaria(conexao, alvo) -> str:
    senha = gerar_senha_temporaria()
    conexao.execute(
        "UPDATE usuarios SET senha_hash = ?, senha_temporaria = 1 WHERE id = ?",
        (_embaralhar(senha), alvo["id"]),
    )
    # Desconecta a pessoa e tira um eventual bloqueio por senhas erradas
    conexao.execute("DELETE FROM sessoes WHERE usuario_id = ?", (alvo["id"],))
    conexao.execute("DELETE FROM tentativas WHERE usuario = ?", (alvo["usuario"],))
    return senha


def redefinir_senha(ator_id: int, alvo_id: int) -> str:
    with banco.transacao() as conexao:
        _exigir_admin(conexao, ator_id)
        if ator_id == alvo_id:
            raise ErroRegra("Para trocar a sua própria senha, use a página “Minha conta”.")
        return _aplicar_senha_temporaria(conexao, _alvo(conexao, alvo_id))


def recuperar_admin(usuario: str) -> str:
    """Usado só pelo recuperar_admin.py, no Terminal do dono do computador."""
    with banco.transacao() as conexao:
        alvo = conexao.execute(
            "SELECT * FROM usuarios WHERE usuario = ? AND tipo = 'admin'", (usuario.strip(),)
        ).fetchone()
        if not alvo:
            raise ErroRegra("Não existe administrador com esse nome de usuário.")
        return _aplicar_senha_temporaria(conexao, alvo)


def mudar_tipo(ator_id: int, alvo_id: int, tipo: str) -> None:
    if tipo not in NOMES_TIPO:
        raise ErroRegra("Tipo de usuário desconhecido.")
    with banco.transacao() as conexao:
        _exigir_admin(conexao, ator_id)
        alvo = _alvo(conexao, alvo_id)
        if alvo["tipo"] == "admin" and tipo == "comum" and _total_admins(conexao) <= 1:
            raise ErroRegra("Este é o último administrador. Promova outra pessoa antes.")
        conexao.execute("UPDATE usuarios SET tipo = ? WHERE id = ?", (tipo, alvo_id))


def excluir_usuario(ator_id: int, alvo_id: int) -> None:
    with banco.transacao() as conexao:
        _exigir_admin(conexao, ator_id)
        if ator_id == alvo_id:
            raise ErroRegra("Você não pode excluir a si mesmo.")
        alvo = _alvo(conexao, alvo_id)
        if alvo["tipo"] == "admin" and _total_admins(conexao) <= 1:
            raise ErroRegra("Este é o último administrador e não pode ser excluído.")
        conexao.execute("DELETE FROM tentativas WHERE usuario = ?", (alvo["usuario"],))
        conexao.execute("DELETE FROM usuarios WHERE id = ?", (alvo_id,))


# ---------------------------------------------------------------- login e sessões

def _origem_bloqueada(conexao, origem_hash: str, agora: float) -> bool:
    conexao.execute(
        "DELETE FROM tentativas_origem WHERE bloqueado_ate <= ? AND desde <= ?",
        (agora, agora - JANELA_ORIGEM),
    )
    linha = conexao.execute(
        "SELECT bloqueado_ate FROM tentativas_origem WHERE origem_hash = ?", (origem_hash,)
    ).fetchone()
    return bool(linha) and linha["bloqueado_ate"] > agora


def _contar_falha_origem(conexao, origem_hash: str, agora: float) -> bool:
    """Soma um erro ao endereço e diz se ele acabou de ser bloqueado."""
    linha = conexao.execute(
        "SELECT * FROM tentativas_origem WHERE origem_hash = ?", (origem_hash,)
    ).fetchone()
    falhas = (linha["falhas"] if linha else 0) + 1
    ate = agora + JANELA_ORIGEM if falhas >= MAX_FALHAS_ORIGEM else 0
    conexao.execute(
        "INSERT OR REPLACE INTO tentativas_origem (origem_hash, falhas, desde, bloqueado_ate)"
        " VALUES (?, ?, ?, ?)",
        (origem_hash, falhas, linha["desde"] if linha else agora, ate),
    )
    return bool(ate)


def entrar(usuario: str, senha: str, origem: str = "") -> str:
    """Confere usuário e senha e devolve o código (token) da nova sessão.

    origem é o endereço de internet de quem tenta entrar (vazio no computador local).
    """
    # Nomes têm no máximo 30 caracteres: cortamos textos gigantes antes de gravar
    usuario = usuario.strip().lower()[:31]
    origem_hash = _resumo(origem) if origem else ""
    if not usuario or not senha:
        raise ErroRegra("Preencha o nome de usuário e a senha.")
    bloqueado = ErroRegra("Muitas tentativas erradas. Aguarde 5 minutos e tente de novo.")

    with banco.transacao() as conexao:
        agora = time.time()
        if origem_hash and _origem_bloqueada(conexao, origem_hash, agora):
            raise ErroRegra("Muitas tentativas erradas. Aguarde 15 minutos e tente de novo.")
        tentativa = conexao.execute(
            "SELECT * FROM tentativas WHERE usuario = ?", (usuario,)
        ).fetchone()
        if tentativa and tentativa["bloqueado_ate"] > agora:
            raise bloqueado

        linha = conexao.execute("SELECT * FROM usuarios WHERE usuario = ?", (usuario,)).fetchone()
        certa = _confere(senha, linha["senha_hash"] if linha else _HASH_FALSO)

        if linha and certa:
            conexao.execute("DELETE FROM tentativas WHERE usuario = ?", (usuario,))
            conexao.execute("DELETE FROM sessoes WHERE expira_em < ?", (agora,))
            token = secrets.token_urlsafe(32)
            conexao.execute(
                "INSERT INTO sessoes (token_hash, usuario_id, expira_em) VALUES (?, ?, ?)",
                (_resumo(token), linha["id"], agora + DURACAO_SESSAO),
            )
            return token

        # Senha errada: conta a falha. O erro é levantado fora da transação,
        # para a contagem ficar gravada.
        falhas = (tentativa["falhas"] if tentativa else 0) + 1
        ate = 0
        if falhas >= MAX_FALHAS:
            falhas, ate = 0, agora + TEMPO_BLOQUEIO
        conexao.execute(
            "INSERT OR REPLACE INTO tentativas (usuario, falhas, bloqueado_ate) VALUES (?, ?, ?)",
            (usuario, falhas, ate),
        )
        origem_travou = bool(origem_hash) and _contar_falha_origem(conexao, origem_hash, agora)

    if origem_travou:
        raise ErroRegra("Muitas tentativas erradas. Aguarde 15 minutos e tente de novo.")
    if ate:
        raise bloqueado
    raise ErroRegra("Usuário ou senha incorretos.")


def _resumo(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def usuario_da_sessao(token: str, renovar: bool = True):
    """Devolve o usuário dono da sessão, ou None se ela não vale mais."""
    if not token:
        return None
    agora = time.time()
    linhas = banco.consultar(
        "SELECT u.*, s.expira_em FROM sessoes s JOIN usuarios u ON u.id = s.usuario_id"
        " WHERE s.token_hash = ? AND s.expira_em > ?",
        (_resumo(token), agora),
    )
    if not linhas:
        return None
    usuario = dict(linhas[0])
    # Renova o prazo, no máximo uma vez por minuto para não gravar à toa
    if renovar and usuario["expira_em"] < agora + DURACAO_SESSAO - 60:
        with banco.transacao() as conexao:
            conexao.execute(
                "UPDATE sessoes SET expira_em = ? WHERE token_hash = ?",
                (agora + DURACAO_SESSAO, _resumo(token)),
            )
    return usuario


def sair(token: str) -> None:
    if token:
        with banco.transacao() as conexao:
            conexao.execute("DELETE FROM sessoes WHERE token_hash = ?", (_resumo(token),))


def trocar_senha(token: str, senha_atual, nova: str, confirmacao: str) -> None:
    """Troca a senha de quem está logado e desconecta os outros aparelhos.

    senha_atual só pode ser None na troca obrigatória da senha temporária.
    """
    usuario = usuario_da_sessao(token)
    if not usuario:
        raise ErroRegra("Sua sessão terminou. Entre de novo.")
    if senha_atual is None:
        if not usuario["senha_temporaria"]:
            raise ErroRegra("Informe a senha atual.")
    elif not _confere(senha_atual, usuario["senha_hash"]):
        raise ErroRegra("A senha atual está incorreta.")
    validar_senha_nova(nova)
    if nova != confirmacao:
        raise ErroRegra("As duas senhas novas não são iguais.")
    if _confere(nova, usuario["senha_hash"]):
        raise ErroRegra("A senha nova precisa ser diferente da atual.")
    with banco.transacao() as conexao:
        conexao.execute(
            "UPDATE usuarios SET senha_hash = ?, senha_temporaria = 0 WHERE id = ?",
            (_embaralhar(nova), usuario["id"]),
        )
        conexao.execute(
            "DELETE FROM sessoes WHERE usuario_id = ? AND token_hash <> ?",
            (usuario["id"], _resumo(token)),
        )


# ---------------------------------------------------------------- carteira

LIMITE_CARTEIRA = 30


def listar_carteira(usuario_id: int) -> list:
    """Lista de (código, nome) na ordem em que foram adicionados."""
    linhas = banco.consultar(
        "SELECT codigo, nome FROM carteira WHERE usuario_id = ? ORDER BY id", (usuario_id,)
    )
    return [(linha["codigo"], linha["nome"]) for linha in linhas]


def adicionar_acao(usuario_id: int, codigo: str, nome: str) -> None:
    with banco.transacao() as conexao:
        total = conexao.execute(
            "SELECT COUNT(*) FROM carteira WHERE usuario_id = ?", (usuario_id,)
        ).fetchone()[0]
        if total >= LIMITE_CARTEIRA:
            raise ErroRegra(f"A carteira pode ter no máximo {LIMITE_CARTEIRA} ações.")
        try:
            conexao.execute(
                "INSERT INTO carteira (usuario_id, codigo, nome) VALUES (?, ?, ?)",
                (usuario_id, codigo, nome),
            )
        except sqlite3.IntegrityError:
            raise ErroRegra(f"{codigo} já está na sua carteira.") from None


def remover_acao(usuario_id: int, codigo: str) -> None:
    with banco.transacao() as conexao:
        conexao.execute(
            "DELETE FROM carteira WHERE usuario_id = ? AND codigo = ?", (usuario_id, codigo)
        )
