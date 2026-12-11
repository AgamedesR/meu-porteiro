"""Rotas HTTP das unidades, aninhadas dentro do condomínio.

Só recebe a requisição, chama o service e devolve a resposta.
Quem pode chamar cada rota é decidido pelas dependências.
"""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencias import RESPOSTAS_DE_ACESSO, exigir_papel_no_condominio
from app.schemas.unidade import UnidadeCriar, UnidadeLer
from app.schemas.morador import MoradorSemContato
from app.services import morador as service_morador
from app.services import unidade as service

router = APIRouter(
    prefix="/condominios/{condominio_id}/unidades", tags=["unidades"]
)


@router.post(
    "",
    response_model=UnidadeLer,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exigir_papel_no_condominio("admin", "sindico"))],
    responses={
        **RESPOSTAS_DE_ACESSO,
        409: {"description": "Número já usado neste condomínio"},
    },
)
def criar(condominio_id: int, dados: UnidadeCriar, db: Session = Depends(get_db)):
    """Cadastra uma unidade no condomínio indicado na URL."""
    return service.criar_unidade(db, condominio_id, dados)


@router.get(
    "",
    response_model=list[UnidadeLer],
    dependencies=[
        Depends(exigir_papel_no_condominio("admin", "sindico", "porteiro"))
    ],
    responses=RESPOSTAS_DE_ACESSO,
)
def listar(condominio_id: int, db: Session = Depends(get_db)):
    """Lista as unidades do condomínio indicado na URL."""
    return service.listar_unidades(db, condominio_id)


@router.get(
    "/{unidade_id}/moradores",
    response_model=list[MoradorSemContato],
    dependencies=[
        Depends(exigir_papel_no_condominio("admin", "sindico", "porteiro"))
    ],
    responses={
        **RESPOSTAS_DE_ACESSO,
        404: {"description": "Condomínio ou unidade não encontrados"},
    },
)
def listar_moradores(condominio_id: int, unidade_id: int, db: Session = Depends(get_db)):
    """Lista os moradores ativos da unidade, só com id e nome (sem telefone)."""
    return service_morador.listar_moradores_da_unidade(db, condominio_id, unidade_id)