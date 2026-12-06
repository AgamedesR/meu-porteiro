"""Rotas de autenticação."""
from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.auth import Token
from app.seguranca import criar_token_de_acesso
from app.services import auth as service

router = APIRouter(prefix="/auth", tags=["autenticacao"])


@router.post(
    "/login",
    response_model=Token,
    responses={401: {"description": "Login ou senha incorretos"}},
)
def login(
    formulario: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Confere o login e a senha e devolve um token de acesso.

    Os campos do formulário se chamam username e password (padrão OAuth2);
    o username é o login do usuário.
    """
    usuario = service.autenticar(db, formulario.username, formulario.password)
    return Token(access_token=criar_token_de_acesso(usuario.id))