"""Caixa de entrada do WhatsApp simulado (só para desenvolvimento).

Só é registrada quando SIMULADOR_ATIVO=true. Mostra as mensagens que "chegaram"
a um telefone, para quem desenvolve fazer o papel do morador e ler o código de
retirada. Exige um administrador por precaução: ela expõe os códigos, que o
porteiro não pode ver.
"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencias import exigir_admin
from app.models.notificacao import Notificacao
from app.schemas.comum import DataHoraUtc

router = APIRouter(
    prefix="/simulador", tags=["simulador"], dependencies=[Depends(exigir_admin)]
)


class MensagemSimulada(BaseModel):
    """Uma mensagem que chegou ao telefone simulado."""

    model_config = ConfigDict(from_attributes=True)

    encomenda_id: int
    telefone: str
    texto: str
    enviada_em: DataHoraUtc | None


@router.get("/mensagens", response_model=list[MensagemSimulada])
def caixa_de_entrada(
    telefone: str = Query(pattern=r"^\d{12,13}$"),
    db: Session = Depends(get_db),
):
    """Mensagens recebidas por um telefone, da mais recente para a mais antiga.

    O telefone vai no formato do WhatsApp: código do país e só dígitos
    (por exemplo, 5583999990000). Só aparecem as mensagens que foram enviadas.
    """
    consulta = (
        select(Notificacao)
        .where(Notificacao.telefone == telefone, Notificacao.status == "enviada")
        .order_by(Notificacao.id.desc())
    )
    return list(db.scalars(consulta))