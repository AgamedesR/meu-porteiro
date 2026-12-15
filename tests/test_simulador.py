"""Testes do simulador de WhatsApp (só para desenvolvimento)."""
import pytest

from app.config import settings
from app.whatsapp import (
    EnviadorIndisponivel,
    EnviadorSimulado,
    FalhaNoEnvio,
    obter_enviador,
)

TEL_ANA = "5583988880000"
TEL_MARIA = "5583999990000"


def cadastrar_morador(client, condominio_id, unidade_id, nome, telefone, headers):
    """Atalho para cadastrar um morador nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/moradores",
        json={"unidade_id": unidade_id, "nome": nome, "telefone": telefone},
        headers=headers,
    ).json()


def registrar(client, condominio_id, headers, **campos):
    """Atalho para registrar uma encomenda nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/encomendas", json=campos, headers=headers
    )


def caixa(client, telefone, headers):
    """Atalho para ler a caixa de entrada de um telefone simulado."""
    return client.get(
        "/simulador/mensagens", params={"telefone": telefone}, headers=headers
    )


@pytest.fixture()
def moradores(client, condominio, unidade, headers_admin):
    """A Ana e a Maria, moradoras da unidade 901."""
    cadastrar_morador(
        client, condominio["id"], unidade["id"], "Ana", "83988880000", headers_admin
    )
    cadastrar_morador(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
    )


def test_caixa_de_entrada_mostra_a_mensagem_com_o_codigo(
    client,
    condominio,
    unidade,
    moradores,
    headers_admin,
    headers_porteiro,
    codigo_da_encomenda,
):
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()

    resposta = caixa(client, TEL_MARIA, headers_admin)

    assert resposta.status_code == 200
    mensagens = resposta.json()
    assert len(mensagens) == 1
    assert mensagens[0]["encomenda_id"] == encomenda["id"]
    assert mensagens[0]["telefone"] == TEL_MARIA
    assert f"*{codigo_da_encomenda(encomenda['id'])}*" in mensagens[0]["texto"]


def test_caixa_de_entrada_so_mostra_o_que_foi_enviado(
    client, condominio, unidade, moradores, headers_admin, headers_porteiro, enviador
):
    enviador.falhar_para = {TEL_ANA}
    registrar(client, condominio["id"], headers_porteiro, unidade_id=unidade["id"])

    # A mensagem da Ana falhou, então nunca "chegou" ao telefone dela
    assert caixa(client, TEL_ANA, headers_admin).json() == []
    assert len(caixa(client, TEL_MARIA, headers_admin).json()) == 1


def test_caixa_de_entrada_filtra_pelo_telefone(
    client, condominio, unidade, moradores, headers_admin, headers_porteiro
):
    registrar(client, condominio["id"], headers_porteiro, unidade_id=unidade["id"])

    mensagens = caixa(client, TEL_ANA, headers_admin).json()

    assert len(mensagens) == 1
    assert all(m["telefone"] == TEL_ANA for m in mensagens)


def test_caixa_de_entrada_exige_administrador(
    client, headers_sindico, headers_porteiro
):
    sem_login = client.get("/simulador/mensagens", params={"telefone": TEL_MARIA})
    porteiro = caixa(client, TEL_MARIA, headers_porteiro)
    sindico = caixa(client, TEL_MARIA, headers_sindico)

    # A caixa expõe os códigos, que só o morador pode conhecer
    assert sem_login.status_code == 401
    assert porteiro.status_code == 403
    assert sindico.status_code == 403


def test_caixa_de_entrada_rejeita_telefone_invalido(client, headers_admin):
    resposta = caixa(client, "123", headers_admin)

    assert resposta.status_code == 422


def test_enviador_simulado_so_com_o_simulador_ativo(monkeypatch):
    monkeypatch.setattr(settings, "simulador_ativo", True)

    assert isinstance(obter_enviador(), EnviadorSimulado)


def test_sem_o_simulador_o_enviador_recusa_com_explicacao(monkeypatch):
    monkeypatch.setattr(settings, "simulador_ativo", False)

    enviador = obter_enviador()

    assert isinstance(enviador, EnviadorIndisponivel)
    with pytest.raises(FalhaNoEnvio):
        enviador.enviar("5583999990000", "olá")