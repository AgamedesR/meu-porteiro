"""Segurança: guarda e confere senhas.

Senhas nunca são guardadas como texto: guardamos só o hash.
"""
from pwdlib import PasswordHash

# recommended() escolhe o Argon2, um algoritmo feito para ser lento de
# propósito, o que dificulta testar milhões de senhas por segundo
_hasher = PasswordHash.recommended()


def gerar_hash(senha: str) -> str:
    """Transforma a senha em um hash seguro, com sal aleatorio (random salt) embutido"""
    return _hasher.hash(senha)


def verificar_senha(senha: str, senha_hash: str) -> bool:
    """Confere se a senha digitada corresponde ao hash guardado."""
    return _hasher.verify(senha, senha_hash)