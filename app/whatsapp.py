"""Envio de mensagens de WhatsApp.

O resto do sistema só conhece a interface EnviadorDeMensagens. Há três
implementações:
- a simulada, só para desenvolvimento;
- a do gateway, que fala por HTTP com o serviço que mantém a sessão do WhatsApp;
- a indisponível, para quando nada está configurado.
"""
import logging
from functools import lru_cache
from typing import Protocol

import httpx

from app.config import settings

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


class EnviadorIndisponivel:
    """Sem WhatsApp configurado: recusa com uma explicação honesta.

    É melhor falhar de verdade do que fingir que o morador foi avisado.
    """

    canal = "indisponivel"

    def enviar(self, telefone: str, texto: str) -> None:
        raise FalhaNoEnvio("O envio por WhatsApp não está configurado")


class EnviadorGateway:
    """Envia pelo gateway de WhatsApp, um serviço à parte que mantém a sessão.

    Toda falha (rede, lentidão, recusa do gateway) vira FalhaNoEnvio, que o
    serviço de aviso trata como uma falha esperada e registra, sem derrubar
    o aviso aos outros moradores.
    """

    canal = "gateway"

    def __init__(
        self, url: str, token: str = "", cliente: httpx.Client | None = None
    ):
        self._url = url.rstrip("/")
        self._cabecalhos = {"Authorization": f"Bearer {token}"} if token else {}
        # Quem espera a resposta é o porteiro, então o prazo é curto
        self._cliente = cliente or httpx.Client(timeout=10.0)

    def enviar(self, telefone: str, texto: str) -> None:
        try:
            resposta = self._cliente.post(
                f"{self._url}/enviar",
                json={"telefone": telefone, "texto": texto},
                headers=self._cabecalhos,
            )
        except httpx.HTTPError as erro:
            raise FalhaNoEnvio("O gateway de WhatsApp não respondeu") from erro
        if not resposta.is_success:
            raise FalhaNoEnvio(
                f"O gateway de WhatsApp recusou o envio (código {resposta.status_code})"
            )


@lru_cache
def _gateway(url: str, token: str) -> EnviadorGateway:
    """Um único enviador por configuração, para reaproveitar as conexões."""
    return EnviadorGateway(url, token)


def obter_enviador() -> EnviadorDeMensagens:
    """Escolhe o canal de envio. As rotas o recebem como dependência.

    A ordem importa: com o simulador ligado, nada sai de verdade, mesmo que o
    gateway esteja configurado. Isso evita mandar mensagens reais por engano
    durante o desenvolvimento.
    """
    if settings.simulador_ativo:
        return EnviadorSimulado()
    if settings.whatsapp_gateway_url:
        return _gateway(settings.whatsapp_gateway_url, settings.whatsapp_gateway_token)
    return EnviadorIndisponivel()