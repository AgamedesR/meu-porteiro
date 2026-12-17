"""Testes do adaptador do gateway de WhatsApp (sem nenhum WhatsApp de verdade)."""
import json

import httpx
import pytest

from app.config import settings
from app.whatsapp import (
    EnviadorGateway,
    EnviadorIndisponivel,
    EnviadorSimulado,
    FalhaNoEnvio,
    obter_enviador,
)


def gateway_de_mentira(resposta, chamadas):
    """Cria um EnviadorGateway ligado a um gateway que responde `resposta`.

    `resposta` pode ser uma httpx.Response ou uma exceção a levantar.
    Cada requisição recebida é guardada em `chamadas`.
    """

    def tratador(requisicao):
        chamadas.append(requisicao)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta

    cliente = httpx.Client(transport=httpx.MockTransport(tratador))
    return EnviadorGateway("http://gateway.local:3000/", "segredo-do-gateway", cliente)


def test_envia_ao_gateway_com_telefone_texto_e_token():
    chamadas = []
    enviador = gateway_de_mentira(httpx.Response(200, json={"ok": True}), chamadas)

    enviador.enviar("5583999990000", "Chegou uma encomenda")

    assert len(chamadas) == 1
    requisicao = chamadas[0]
    assert requisicao.method == "POST"
    assert str(requisicao.url) == "http://gateway.local:3000/enviar"
    assert json.loads(requisicao.content) == {
        "telefone": "5583999990000",
        "texto": "Chegou uma encomenda",
    }
    assert requisicao.headers["authorization"] == "Bearer segredo-do-gateway"


def test_gateway_que_recusa_vira_falha_no_envio():
    enviador = gateway_de_mentira(httpx.Response(500), [])

    with pytest.raises(FalhaNoEnvio) as erro:
        enviador.enviar("5583999990000", "olá")

    assert "500" in str(erro.value)


@pytest.mark.parametrize(
    "falha",
    [httpx.ConnectError("sem conexão"), httpx.ReadTimeout("demorou demais")],
)
def test_gateway_fora_do_ar_ou_lento_vira_falha_no_envio(falha):
    enviador = gateway_de_mentira(falha, [])

    with pytest.raises(FalhaNoEnvio) as erro:
        enviador.enviar("5583999990000", "olá")

    assert "não respondeu" in str(erro.value)


def test_a_mensagem_de_erro_nao_vaza_o_token():
    enviador = gateway_de_mentira(httpx.ConnectError("sem conexão"), [])

    with pytest.raises(FalhaNoEnvio) as erro:
        enviador.enviar("5583999990000", "olá")

    assert "segredo-do-gateway" not in str(erro.value)


def test_simulador_ligado_tem_prioridade_sobre_o_gateway(monkeypatch):
    monkeypatch.setattr(settings, "simulador_ativo", True)
    monkeypatch.setattr(settings, "whatsapp_gateway_url", "http://gateway.local:3000")

    # Protege contra mensagens reais durante o desenvolvimento
    assert isinstance(obter_enviador(), EnviadorSimulado)


def test_com_gateway_configurado_e_simulador_desligado_usa_o_gateway(monkeypatch):
    monkeypatch.setattr(settings, "simulador_ativo", False)
    monkeypatch.setattr(settings, "whatsapp_gateway_url", "http://gateway.local:3000")
    monkeypatch.setattr(settings, "whatsapp_gateway_token", "segredo")

    assert isinstance(obter_enviador(), EnviadorGateway)


def test_sem_gateway_e_sem_simulador_o_envio_fica_indisponivel(monkeypatch):
    monkeypatch.setattr(settings, "simulador_ativo", False)
    monkeypatch.setattr(settings, "whatsapp_gateway_url", "")

    assert isinstance(obter_enviador(), EnviadorIndisponivel)