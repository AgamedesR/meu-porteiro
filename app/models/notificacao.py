"""Notificação: uma mensagem enviada (ou tentada) a um morador sobre uma encomenda.

Cada tentativa vira uma linha antes de o envio acontecer ("pendente") e é depois
atualizada com o resultado. Assim nada se perde se o envio falhar ou o servidor
cair. O telefone é uma cópia do que o morador tinha na hora, no formato do WhatsApp.
"""
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.tempo import agora_utc

if TYPE_CHECKING:
    from app.models.morador import Morador


class Notificacao(Base):
    __tablename__ = "notificacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    encomenda_id: Mapped[int] = mapped_column(ForeignKey("encomendas.id"), index=True)
    morador_id: Mapped[int] = mapped_column(ForeignKey("moradores.id"))
    telefone: Mapped[str] = mapped_column(String(20))
    canal: Mapped[str] = mapped_column(String(20))
    texto: Mapped[str] = mapped_column(String(1000))
    # pendente: gravada e ainda sem resultado; enviada; falhou
    status: Mapped[str] = mapped_column(String(20), default="pendente")
    erro: Mapped[str | None] = mapped_column(String(300))
    criada_em: Mapped[datetime] = mapped_column(default=agora_utc)
    enviada_em: Mapped[datetime | None]

    morador: Mapped["Morador"] = relationship()