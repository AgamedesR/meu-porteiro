"""Schemas da retirada."""
from app.schemas.comum import DataHoraUtc

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RetiradaCriar(BaseModel):
    """Dados informados ao confirmar a retirada.

    O condomínio e o código vêm da URL, e o porteiro é quem está logado.
    É preciso dizer quem retirou: um morador da unidade OU o nome de um
    terceiro, nunca os dois.
    """

    retirado_por_morador_id: int | None = None
    retirado_por_nome: str | None = Field(default=None, min_length=1, max_length=120)

    @model_validator(mode="after")
    def exigir_um_retirante(self):
        """Garante que exatamente um dos dois campos foi informado."""
        informados = [
            self.retirado_por_morador_id is not None,
            self.retirado_por_nome is not None,
        ]
        if sum(informados) != 1:
            raise ValueError(
                "Informe quem retirou: um morador (retirado_por_morador_id) "
                "ou o nome de um terceiro (retirado_por_nome), mas não os dois"
            )
        return self


class RetiradaLer(BaseModel):
    """Dados devolvidos sobre uma retirada."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    encomenda_id: int
    porteiro_id: int
    retirada_em: DataHoraUtc
    retirado_por_morador_id: int | None
    retirado_por_nome: str | None