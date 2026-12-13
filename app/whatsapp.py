"""Envio de mensagens de WhatsApp.

O resto do sistema só conhece a interface EnviadorDeMensagens. Hoje existe uma
única implementação, a simulada; o WhatsApp de verdade entra depois como outra
implementação, sem mexer nas regras de aviso.
"""
import logging
from typing import Protocol

logger = logging.getLogger("meu_porteiro.whatsapp")


class FalhaNoEnvio(Exception):
    """Não foi possível entregar a mensagem ao canal."""


class EnviadorDeMensagens(Protocol):
    """O que qualquer canal de envio precisa saber fazer."""

    canal: str

    def enviar(self, telefone: str, texto: str) -> None:
        """Envia o texto ao telefone (formato internacional, só dígitos).

        Levanta FalhaNoEnvio se a mensagem não puder ser entregue.
        """
        ...


class EnviadorSimulado:
    """WhatsApp de mentira: só registra no log, como se a mensagem tivesse saído."""

    canal = "simulado"

    def enviar(self, telefone: str, texto: str) -> None:
        logger.info("[WhatsApp simulado] para %s: %s", telefone, texto)


def obter_enviador() -> EnviadorDeMensagens:
    """Devolve o canal de envio em uso. As rotas o recebem como dependência."""
    return EnviadorSimulado()