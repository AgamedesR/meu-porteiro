"""Schemas e tipos compartilhados por vários recursos."""
from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel


class AtivoAtualizar(BaseModel):
    """Liga ou desliga o acesso de um usuário ou o cadastro de um morador."""

    ativo: bool


def _como_utc(valor: datetime) -> datetime:
    """Marca como UTC um horário guardado sem fuso, para a API deixar claro."""
    if valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor


# Um datetime que sai da API sempre com fuso (UTC), por exemplo
# "2026-12-11T01:08:42Z", e nunca ambíguo
DataHoraUtc = Annotated[datetime, AfterValidator(_como_utc)]