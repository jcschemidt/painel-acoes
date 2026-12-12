"""Banco de dados SQLite: um único arquivo, app.db.

No computador ele fica em dados/. No Railway, no disco permanente (volume).
"""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    nome             TEXT    NOT NULL,
    usuario          TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    email            TEXT    NOT NULL,
    senha_hash       BLOB    NOT NULL,
    tipo             TEXT    NOT NULL CHECK (tipo IN ('admin', 'comum')),
    senha_temporaria INTEGER NOT NULL DEFAULT 0
);

-- Quem está logado. Guardamos só o resumo (hash) do código que fica no cookie.
CREATE TABLE IF NOT EXISTS sessoes (
    token_hash TEXT    PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    expira_em  REAL    NOT NULL
);

-- Senhas erradas seguidas, para bloquear tentativas de adivinhação.
CREATE TABLE IF NOT EXISTS tentativas (
    usuario       TEXT    PRIMARY KEY,
    falhas        INTEGER NOT NULL,
    bloqueado_ate REAL    NOT NULL DEFAULT 0
);

-- O mesmo, contado por endereço de internet (guardamos só o resumo do endereço).
CREATE TABLE IF NOT EXISTS tentativas_origem (
    origem_hash   TEXT    PRIMARY KEY,
    falhas        INTEGER NOT NULL,
    desde         REAL    NOT NULL,
    bloqueado_ate REAL    NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS carteira (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    codigo     TEXT    NOT NULL,
    nome       TEXT    NOT NULL,
    UNIQUE (usuario_id, codigo)
);
"""


def no_railway() -> bool:
    """O Railway cria esta variável sozinho em todo servidor dele."""
    return bool(os.environ.get("RAILWAY_ENVIRONMENT_ID"))


def _pasta_escolhida():
    return os.environ.get("APP_PASTA_DADOS") or os.environ.get("RAILWAY_VOLUME_MOUNT_PATH")


def falta_disco() -> bool:
    """No servidor sem disco permanente, tudo seria apagado a cada nova versão."""
    return no_railway() and not _pasta_escolhida()


def pasta_dados() -> Path:
    """Pasta onde ficam o banco e o registro de erros (os testes usam outra)."""
    if falta_disco():
        raise RuntimeError("Servidor sem disco permanente: crie um volume no Railway.")
    pasta = Path(_pasta_escolhida() or RAIZ / "dados")
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def _abrir() -> sqlite3.Connection:
    conexao = sqlite3.connect(pasta_dados() / "app.db", timeout=10, isolation_level=None)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    return conexao


@contextmanager
def transacao():
    """Abre o banco com trava de escrita: ou tudo é gravado, ou nada é.

    A trava impede que duas pessoas, ao mesmo tempo, passem por uma conferência
    como "este é o último administrador?".
    """
    conexao = _abrir()
    try:
        conexao.execute("BEGIN IMMEDIATE")
        try:
            yield conexao
        except BaseException:
            conexao.execute("ROLLBACK")
            raise
        conexao.execute("COMMIT")
    finally:
        conexao.close()


def consultar(sql: str, parametros: tuple = ()) -> list:
    """Faz uma leitura simples e devolve a lista de linhas."""
    conexao = _abrir()
    try:
        return conexao.execute(sql, parametros).fetchall()
    finally:
        conexao.close()


def criar_tabelas() -> None:
    """Cria as tabelas que ainda não existem. Nunca apaga dados."""
    conexao = _abrir()
    try:
        conexao.executescript(ESQUEMA)
    finally:
        conexao.close()
