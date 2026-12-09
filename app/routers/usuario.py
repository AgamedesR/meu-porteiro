"""Rotas HTTP dos usuários, aninhadas dentro do condomínio."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencias import RESPOSTAS_DE_ACESSO, exigir_papel_no_condominio
from app.models.usuario import Usuario
from app.schemas.usuario import UsuarioCriar, UsuarioLer
from app.services import usuario as service

router = APIRouter(
    prefix="/condominios/{condominio_id}/usuarios", tags=["usuarios"]
)

PAPEIS_DE_GESTAO = ("admin", "sindico")


@router.post(
    "",
    response_model=UsuarioLer,
    status_code=status.HTTP_201_CREATED,
    responses={
        **RESPOSTAS_DE_ACESSO,
        409: {"description": "Login já está em uso"},
    },
)
def criar(
    condominio_id: int,
    dados: UsuarioCriar,
    criador: Usuario = Depends(exigir_papel_no_condominio(*PAPEIS_DE_GESTAO)),
    db: Session = Depends(get_db),
):
    """Cadastra um porteiro ou um síndico.

    Síndicos só podem ser cadastrados por administradores.
    """
    return service.criar_usuario(db, condominio_id, dados, criador)


@router.get(
    "",
    response_model=list[UsuarioLer],
    dependencies=[Depends(exigir_papel_no_condominio(*PAPEIS_DE_GESTAO))],
    responses=RESPOSTAS_DE_ACESSO,
)
def listar(
    condominio_id: int, apenas_ativos: bool = True, db: Session = Depends(get_db)
):
    """Lista os usuários do condomínio. Use ?apenas_ativos=false para todos."""
    return service.listar_usuarios(db, condominio_id, apenas_ativos)