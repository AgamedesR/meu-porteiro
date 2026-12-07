"""Comandos de administração, executados no terminal do servidor.

Uso:
    python -m app.cli criar-admin --nome "Seu Nome" --login seu.login
"""
import argparse
import getpass
import sys

from pydantic import ValidationError

from app.db import SessionLocal
from app.exceptions import Conflito
from app.schemas.usuario import AdminCriar
from app.services import usuario as service


def criar_admin(args: argparse.Namespace) -> int:
    """Pede a senha sem mostrá-la na tela e cria o administrador."""
    # A senha não vai como argumento: ficaria no histórico do terminal
    senha = getpass.getpass("Senha: ")
    if senha != getpass.getpass("Repita a senha: "):
        print("As senhas não conferem.")
        return 1

    try:
        dados = AdminCriar(nome=args.nome, login=args.login, senha=senha)
    except ValidationError as erro:
        for problema in erro.errors():
            # Mostra só o campo e a mensagem, nunca o valor digitado
            print(f"Erro em '{problema['loc'][0]}': {problema['msg']}")
        return 1

    with SessionLocal() as db:
        try:
            admin = service.criar_admin(db, dados)
        except Conflito as erro:
            print(erro)
            return 1
    print(f"Administrador '{admin.login}' criado (id {admin.id}).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    subcomandos = parser.add_subparsers(dest="comando", required=True)

    admin = subcomandos.add_parser("criar-admin", help="cria um administrador")
    admin.add_argument("--nome", required=True)
    admin.add_argument("--login", required=True)
    admin.set_defaults(funcao=criar_admin)

    args = parser.parse_args()
    return args.funcao(args)


if __name__ == "__main__":
    sys.exit(main())