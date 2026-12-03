"""Rotas HTTP das encomendas, aninhadas dentro do condomínio.

Só recebe a requisição, chama o service e devolve a resposta.
"""
from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.encomenda import EncomendaConferencia, EncomendaCriar, EncomendaLer
from app.schemas.retirada import RetiradaCriar, RetiradaLer
from app.services import encomenda as service
from app.services import retirada as service_retirada

router = APIRouter(
    prefix="/condominios/{condominio_id}/encomendas", tags=["encomendas"]
)


@router.post(
    "",
    response_model=EncomendaLer,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "Condomínio, unidade ou destinatário não encontrados"},
        409: {"description": "Sem códigos de retirada livres"},
    },
)
def registrar(
    condominio_id: int, dados: EncomendaCriar, db: Session = Depends(get_db)
):
    """Registra a chegada de uma encomenda e gera o código de retirada."""
    return service.registrar_encomenda(db, condominio_id, dados)


@router.get(
    "",
    response_model=list[EncomendaLer],
    responses={404: {"description": "Condomínio não encontrado"}},
)
def listar(
    condominio_id: int,
    unidade_id: int | None = None,
    apenas_abertas: bool = True,
    db: Session = Depends(get_db),
):
    """Lista as encomendas do condomínio.

    Filtros opcionais: ?unidade_id=1 e ?apenas_abertas=false.
    """
    return service.listar_encomendas(db, condominio_id, unidade_id, apenas_abertas)


@router.get(
    "/codigo/{codigo}",
    response_model=EncomendaConferencia,
    responses={404: {"description": "Condomínio ou código não encontrados"}},
)
def conferir_por_codigo(
    condominio_id: int,
    codigo: str = Path(pattern=r"^\d{4}$"),
    db: Session = Depends(get_db),
):
    """Mostra a encomenda de um código de retirada, para o porteiro conferir.

    Só leitura: não altera nada. A retirada é confirmada em outra rota.
    """
    return service.buscar_aberta_por_codigo(db, condominio_id, codigo)


@router.post(
    "/codigo/{codigo}/retirada",
    response_model=RetiradaLer,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "Código, porteiro ou morador não encontrados"},
        409: {"description": "Encomenda já retirada"},
    },
)
def confirmar_retirada(
    condominio_id: int,
    dados: RetiradaCriar,
    codigo: str = Path(pattern=r"^\d{4}$"),
    db: Session = Depends(get_db),
):
    """Confirma a entrega: registra a retirada e marca a encomenda como retirada."""
    return service_retirada.confirmar_retirada(db, condominio_id, codigo, dados)