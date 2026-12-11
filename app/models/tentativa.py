"""Tentativa: uma tentativa errada de login ou de código de retirada.

Server para limitar tentativas repetidas. Só as falhas são gravadas.
O momento fica em UTC, sem fuso.
"""
from datetime import datetime

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Tentativa(Base):
    __tablename__ = "tentativas"
    # Índice para a contagem rápida: "falhas deste tipo e chave na janela"
    __table_args__ = (
        Index("ix_tentativas_tipo_chave_momento", "tipo", "chave", "momento"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(20))
    chave: Mapped[str] = mapped_column(String(100))
    momento: Mapped[datetime]