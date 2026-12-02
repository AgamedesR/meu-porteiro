"""Schemas da encomenda."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EncomendaCriar(BaseModel):
    """Dados informados pelo porteiro ao registrar a chegada de uma encomenda.

    O condomínio vem da URL. O código de retirada e o status são gerados
    pelo sistema, e por isso não aparecem aqui.
    """

    unidade_id: int
    destinatario_id: int | None = None
    destinatario_nome: str | None = Field(default=None, max_length=120)
    transportadora: str | None = Field(default=None, max_length=50)
    observacao: str | None = Field(default=None, max_length=200)


class EncomendaLer(BaseModel):
    """Dados devolvidos sobre uma encomenda."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    condominio_id: int
    unidade_id: int
    destinatario_id: int | None
    destinatario_nome: str | None
    transportadora: str | None
    observacao: str | None
    status: str
    codigo_retirada: str
    recebida_em: datetime
    avisada_em: datetime | None