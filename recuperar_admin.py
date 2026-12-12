"""Se o administrador esquecer a senha e não houver outro para redefinir.

Rode no Terminal, na pasta do projeto:
    .venv/bin/python recuperar_admin.py
"""

from nucleo import autenticacao, banco


def main() -> None:
    banco.criar_tabelas()
    admins = [u for u in autenticacao.listar_usuarios() if u["tipo"] == "admin"]
    if not admins:
        print("Ainda não há ninguém cadastrado. Abra o app para criar o primeiro administrador.")
        return
    print("Administradores:", ", ".join(u["usuario"] for u in admins))
    usuario = input("Qual deles esqueceu a senha? Digite o nome de usuário: ")
    try:
        senha = autenticacao.recuperar_admin(usuario)
    except autenticacao.ErroRegra as erro:
        print(erro)
        return
    print(f"\nSenha temporária (anote agora): {senha}")
    print("Entre no app com ela. Ele vai pedir para você criar uma senha nova.")


if __name__ == "__main__":
    main()
