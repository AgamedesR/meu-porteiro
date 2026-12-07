from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db import Base

class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        # O banco garante a regra: admin não tem condomínio, os outros têm
        CheckConstraint(
            "(papel = 'admin' AND condominio_id IS NULL) "
            "OR (papel <> 'admin' AND condominio_id IS NOT NULL)",
            name="admin_sem_condominio",
        ),
    )


    id: Mapped[int] = mapped_column(primary_key=True)
    condominio_id: Mapped[int | None] = mapped_column(ForeignKey("condominios.id"))
    nome: Mapped[str] = mapped_column(String(120))
    login: Mapped[str] = mapped_column(String(50), unique=True)
    senha_hash: Mapped[str] = mapped_column(String(255))
    papel: Mapped[str] = mapped_column(String(20))
    ativo: Mapped[bool] = mapped_column(default=True)
