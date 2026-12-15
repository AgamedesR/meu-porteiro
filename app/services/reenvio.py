"""Reenvio do aviso aos moradores de uma encomenda.

Há dois pedidos possíveis:
- "Tentar de novo" (apenas_quem_falta=True): avisa só quem ainda não recebeu
  nenhuma mensagem, porque a primeira falhou. Ninguém é incomodado, então
  não há intervalo mínimo.
- "Reenviar" (apenas_quem_falta=False): avisa de novo todos, até quem já
  recebeu (o morador perdeu a mensagem). Exige um intervalo mínimo, para
  ninguém disparar dez mensagens seguidas.

Nos dois casos, cada morador recebe no máximo MAXIMO_DE_AVISOS_POR_MORADOR
avisos por encomenda.
"""
import logging
import math
from collections import Counter
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.exceptions import Conflito, MuitasTentativas, NaoEncontrado
from app.models.encomenda import Encomenda
from app.models.notificacao import Notificacao
from app.schemas.encomenda import AvisoLer, ReenvioLer
from app.services.aviso import avisar_moradores, quem_avisar
from app.services.comum import exigir_condominio
from app.services.encomenda import STATUS_ABERTOS
from app.tempo import agora_utc
from app.whatsapp import EnviadorDeMensagens

INTERVALO_ENTRE_REENVIOS = timedelta(minutes=5)
MAXIMO_DE_AVISOS_POR_MORADOR = 5

logger = logging.getLogger("meu_porteiro.reenvio")


def _exigir_intervalo(notificacoes: list[Notificacao]) -> None:
    """Levanta MuitasTentativas se o último aviso enviado foi há pouco tempo."""
    enviadas = [
        n.enviada_em for n in notificacoes if n.status == "enviada" and n.enviada_em
    ]
    if not enviadas:
        return
    libera_em = max(enviadas) + INTERVALO_ENTRE_REENVIOS
    espera = math.ceil((libera_em - agora_utc()).total_seconds())
    if espera > 0:
        raise MuitasTentativas(
            espera,
            "Para não incomodar os moradores, aguarde alguns minutos "
            "entre um aviso e outro",
        )


def reenviar_aviso(
    db: Session,
    condominio_id: int,
    encomenda_id: int,
    apenas_quem_falta: bool,
    enviador: EnviadorDeMensagens,
) -> ReenvioLer:
    """Reenvia o aviso de uma encomenda aberta e devolve o resultado da rodada."""
    exigir_condominio(db, condominio_id)
    encomenda = db.get(Encomenda, encomenda_id)
    # A mesma mensagem para "não existe" e "é de outro condomínio"
    if encomenda is None or encomenda.condominio_id != condominio_id:
        raise NaoEncontrado("Encomenda não encontrada neste condomínio")
    if encomenda.status not in STATUS_ABERTOS:
        raise Conflito("Esta encomenda já foi retirada")

    anteriores = list(
        db.scalars(select(Notificacao).where(Notificacao.encomenda_id == encomenda.id))
    )
    ja_receberam = {n.morador_id for n in anteriores if n.status == "enviada"}
    avisos_por_morador = Counter(n.morador_id for n in anteriores)

    # O intervalo só vale para reenviar a quem já recebeu: tentar de novo para
    # quem nunca recebeu nada não incomoda ninguém
    if not apenas_quem_falta:
        _exigir_intervalo(anteriores)

    # Quem avisar vem da lista de moradores da unidade, e não das notificações:
    # assim quem nunca teve sequer uma tentativa registrada também entra
    candidatos, para_todos = quem_avisar(db, encomenda)
    alvos = [
        morador
        for morador in candidatos
        if avisos_por_morador[morador.id] < MAXIMO_DE_AVISOS_POR_MORADOR
        and (not apenas_quem_falta or morador.id not in ja_receberam)
    ]
    if not alvos:
        raise Conflito(
            "Não há ninguém a avisar: todos já receberam o aviso ou atingiram "
            "o limite de avisos desta encomenda"
        )

    ultimo_id = (
        db.scalar(
            select(func.max(Notificacao.id)).where(
                Notificacao.encomenda_id == encomenda.id
            )
        )
        or 0
    )
    try:
        avisar_moradores(db, encomenda, enviador, alvos, para_todos)
    except Exception:
        # Mesmo raciocínio do registro: um erro inesperado do envio não pode
        # derrubar a resposta. A notificação fica "pendente" e o erro vai ao log
        logger.exception("Erro inesperado ao reenviar o aviso da encomenda %s", encomenda.id)
        db.rollback()

    desta_rodada = list(
        db.scalars(
            select(Notificacao)
            .where(Notificacao.encomenda_id == encomenda.id, Notificacao.id > ultimo_id)
            .order_by(Notificacao.id)
        )
    )
    return ReenvioLer(
        status=encomenda.status,
        avisos=[AvisoLer(morador=n.morador.nome, status=n.status) for n in desta_rodada],
    )