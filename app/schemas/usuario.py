"""Schemas do usuário."""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UsuarioCriar(BaseModel):
    """Dados informados ao cadastrar um usuário. O condomínio vem da URL."""

    nome: str = Field(min_length=1, max_length=120)
    papel: Literal["porteiro", "sindico"]
    login: str = Field(min_length=3, max_length=50)
    # O limite máximo impede senhas gigantes, já que o hash é lento de propósito
    senha: str = Field(min_length=8, max_length=128)

    @field_validator("login")
    @classmethod
    def normalizar_login(cls, valor: str) -> str:
        """Guarda o login em minúsculas e só com caracteres seguros."""
        login = valor.strip().lower()
        if not re.fullmatch(r"[a-z0-9._-]{3,50}", login):
            raise ValueError(
                "O login deve ter de 3 a 50 caracteres: letras minúsculas, "
                "números, ponto, hífen ou sublinhado"
            )
        return login


class UsuarioLer(BaseModel):
    """Dados devolvidos sobre um usuário. Nunca inclui a senha nem o hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    condominio_id: int
    nome: str
    papel: str
    login: str
    ativo: bool