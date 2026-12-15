"""Schemas da encomenda."""
from typing import Literal
from app.schemas.comum import DataHoraUtc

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
    """Dados devolvidos sobre uma encomenda.

    O código de retirada NÃO está aqui de propósito: só o morador o conhece
    (ele chega por mensagem), e quem registra ou lista nunca o vê.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    condominio_id: int
    unidade_id: int
    destinatario_id: int | None
    destinatario_nome: str | None
    transportadora: str | None
    observacao: str | None
    status: str
    recebida_em: DataHoraUtc
    avisada_em: DataHoraUtc | None


class AvisoLer(BaseModel):
    """O resultado do aviso a um morador. Sem telefone e sem o código."""

    morador: str
    status: Literal["enviada", "falhou", "pendente"]


class EncomendaRegistrada(EncomendaLer):
    """A encomenda recém-registrada, com o resultado dos avisos aos moradores."""

    avisos: list[AvisoLer]


class ReenvioLer(BaseModel):
    """O resultado de um reenvio: a situação da encomenda e os avisos desta rodada."""

    status: str
    avisos: list[AvisoLer]


class MoradorResumo(BaseModel):
    """Só o necessário sobre um morador para o porteiro conferir quem retira."""

    id: int
    nome: str


class EncomendaConferencia(BaseModel):
    """O que o porteiro vê ao digitar um código de retirada.

    Mostra o apartamento e os moradores ativos, sem telefones: o porteiro
    só precisa disso para conferir quem está retirando.
    """

    id: int
    andar: int
    numero: str
    destinatario: str | None
    transportadora: str | None
    observacao: str | None
    recebida_em: DataHoraUtc
    moradores: list[MoradorResumo]