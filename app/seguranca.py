"""Segurança: senhas e tokens de acesso.

Senhas nunca são guardadas como texto: guardamos só o hash.
O token JWT prova quem é o usuário nas chamadas seguintes ao login.
"""
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.config import settings

ALGORITMO = "HS256"

# recommended() escolhe o Argon2, um algoritmo feito para ser lento de
# propósito, o que dificulta testar milhões de senhas por segundo
_hasher = PasswordHash.recommended()


def gerar_hash(senha: str) -> str:
    """Transforma a senha em um hash seguro, com sal aleatório embutido."""
    return _hasher.hash(senha)


def verificar_senha(senha: str, senha_hash: str) -> bool:
    """Confere se a senha digitada corresponde ao hash guardado."""
    return _hasher.verify(senha, senha_hash)


def criar_token_de_acesso(usuario_id: int) -> str:
    """Cria um token assinado que identifica o usuário por um tempo limitado."""
    agora = datetime.now(timezone.utc)
    dados = {
        # "sub" (subject) é o campo padrão para o dono do token, e é texto
        "sub": str(usuario_id),
        "iat": agora,
        "exp": agora + timedelta(minutes=settings.token_expira_em_minutos),
    }
    return jwt.encode(dados, settings.secret_key, algorithm=ALGORITMO)


def ler_token(token: str) -> int | None:
    """Devolve o id do usuário se o token for válido, ou None."""
    try:
        dados = jwt.decode(
            token,
            settings.secret_key,
            # Fixo e obrigatório: nunca aceite o algoritmo que o próprio
            # token declara no cabeçalho
            algorithms=[ALGORITMO],
            # Sem isso, um token sem validade valeria para sempre
            options={"require": ["exp", "sub"]},
        )
        return int(dados["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None


# Hash de uma senha que ninguém usa, só para gastar o mesmo tempo no login
# quando o usuário não existe
_HASH_FALSO = _hasher.hash("senha-que-ninguem-usa")


def gastar_tempo_de_verificacao(senha: str) -> None:
    """Faz uma verificação inútil, para o login inexistente demorar o mesmo."""
    _hasher.verify(senha, _HASH_FALSO)