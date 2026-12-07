"""Dependências compartilhadas pelas rotas: quem está chamando."""
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.exceptions import NaoAutenticado
from app.models.usuario import Usuario
from app.seguranca import ler_token

# tokenUrl diz ao /docs onde fazer o login. O esquema lê o cabeçalho
# "Authorization: Bearer <token>" de cada requisição. Com auto_error=False,
# a ausência do token chega aqui como None, e a mensagem de erro fica
# em um lugar só (a nossa, em português)
esquema_oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

MENSAGEM_DE_FALHA = "Credenciais inválidas"


def usuario_atual(
    token: str | None = Depends(esquema_oauth2),
    db: Session = Depends(get_db),
) -> Usuario:
    """Descobre quem está chamando a partir do token da requisição."""
    usuario_id = ler_token(token) if token else None
    if usuario_id is None:
        raise NaoAutenticado(MENSAGEM_DE_FALHA)

    usuario = db.get(Usuario, usuario_id)
    # Relê o usuário a cada chamada: desativar alguém vale na hora,
    # sem esperar o token expirar
    if usuario is None or not usuario.ativo:
        raise NaoAutenticado(MENSAGEM_DE_FALHA)
    return usuario