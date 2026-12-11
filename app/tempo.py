"""Horários: tudo é gravado em UTC, e só convertido na hora de mostrar."""
from datetime import datetime, timezone


def agora_utc() -> datetime:
    """Momento atual em UTC, sem fuso (o formato em que o banco guarda)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)