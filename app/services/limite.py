"""Limite de tentativas erradas (login e código de retirada).

Só as FALHAS são gravadas. Antes de cada tentativa, contamos quantas falhas
daquela chave caíram na janela de tempo; passou do máximo, a tentativa é
recusada (429) sem sequer ser avaliada.
"""
import math
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.exceptions import MuitasTentativas
from app.models.tentativa import Tentativa

# Falhas mais velhas que isso não servem a nenhuma janela e são apagadas,
# para a tabela não crescer sem fim
GUARDAR_FALHAS_POR = timedelta(days=1)


def agora_utc() -> datetime:
    """Momento atual em UTC, sem fuso (o formato em que o banco guarda)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def exigir_dentro_do_limite(
    db: Session, tipo: str, chave: str, maximo: int, janela_em_minutos: int
) -> None:
    """Levanta MuitasTentativas se a chave já errou demais na janela."""
    janela = timedelta(minutes=janela_em_minutos)
    momentos = list(
        db.scalars(
            select(Tentativa.momento)
            .where(
                Tentativa.tipo == tipo,
                Tentativa.chave == chave,
                Tentativa.momento >= agora_utc() - janela,
            )
            .order_by(Tentativa.momento)
        )
    )
    if len(momentos) >= maximo:
        # O bloqueio acaba quando a falha que "sobra" do limite sair da janela
        libera_em = momentos[len(momentos) - maximo] + janela
        espera = math.ceil((libera_em - agora_utc()).total_seconds())
        raise MuitasTentativas(max(espera, 1))


def registrar_falha(db: Session, tipo: str, chave: str) -> None:
    """Grava uma falha e aproveita para apagar as muito antigas."""
    db.add(Tentativa(tipo=tipo, chave=chave, momento=agora_utc()))
    db.execute(
        delete(Tentativa).where(Tentativa.momento < agora_utc() - GUARDAR_FALHAS_POR)
    )
    db.commit()


def limpar_falhas(db: Session, tipo: str, chave: str) -> None:
    """Apaga as falhas da chave (usado quando o login dá certo)."""
    db.execute(
        delete(Tentativa).where(Tentativa.tipo == tipo, Tentativa.chave == chave)
    )
    db.commit()