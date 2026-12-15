"""Testes do aviso aos moradores ao registrar uma encomenda pela API."""
import pytest
from app.config import settings
from app.main import app
from app.whatsapp import obter_enviador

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


@pytest.fixture()
def moradores(client, condominio, unidade, headers_admin):
    """A Ana e a Maria, moradoras da unidade 901."""
    return {
        "ana": cadastrar_morador(
            client, condominio["id"], unidade["id"], "Ana", "83988880000", headers_admin
        ),
        "maria": cadastrar_morador(
            client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
        ),
    }


def test_registrar_avisa_os_moradores_da_unidade(
    client,
    condominio,
    unidade,
    moradores,
    headers_porteiro,
    enviador,
    codigo_da_encomenda,
):
    resposta = registrar(
        client,
        condominio["id"],
        headers_porteiro,
        unidade_id=unidade["id"],
        destinatario_id=moradores["maria"]["id"],
        transportadora="Correios",
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["avisos"] == [
        {"morador": "Ana", "status": "enviada"},
        {"morador": "Maria", "status": "enviada"},
    ]
    assert corpo["status"] == "avisada"
    assert corpo["avisada_em"] is not None
    assert [telefone for telefone, _ in enviador.enviadas] == [TEL_ANA, TEL_MARIA]
    texto = enviador.enviadas[0][1]
    # O código vai na mensagem ao morador, e não na resposta ao porteiro
    assert codigo_da_encomenda(corpo["id"]) in texto
    assert "*Maria*" in texto


def test_os_avisos_da_resposta_nao_expoem_telefone_nem_codigo(
    client, condominio, unidade, moradores, headers_porteiro
):
    corpo = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()

    for aviso in corpo["avisos"]:
        assert set(aviso) == {"morador", "status"}


def test_falha_no_aviso_nao_desfaz_o_registro(
    client, condominio, unidade, moradores, headers_porteiro, enviador
):
    enviador.falhar_para = {TEL_ANA}

    resposta = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    )

    # A Ana falhou, a Maria recebeu, e a encomenda está registrada
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert [a["status"] for a in corpo["avisos"]] == ["falhou", "enviada"]
    assert corpo["status"] == "avisada"
    lista = client.get(
        f"/condominios/{condominio['id']}/encomendas", headers=headers_porteiro
    ).json()
    assert [e["id"] for e in lista] == [corpo["id"]]


def test_se_todos_falham_a_encomenda_fica_sem_aviso(
    client, condominio, unidade, moradores, headers_porteiro, enviador
):
    enviador.falhar_para = {TEL_ANA, TEL_MARIA}

    resposta = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert [a["status"] for a in corpo["avisos"]] == ["falhou", "falhou"]
    assert corpo["status"] == "recebida"
    assert corpo["avisada_em"] is None


def test_erro_inesperado_no_envio_nao_derruba_o_registro(
    client, condominio, unidade, moradores, headers_porteiro, enviador
):
    enviador.quebrar = True

    resposta = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    )

    # Sem isto o porteiro veria um erro e registraria de novo, duplicando
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["status"] == "recebida"
    assert corpo["avisos"] == [{"morador": "Ana", "status": "pendente"}]
    lista = client.get(
        f"/condominios/{condominio['id']}/encomendas", headers=headers_porteiro
    ).json()
    assert len(lista) == 1


def test_unidade_sem_moradores_nao_avisa_ninguem(
    client, condominio, unidade, headers_porteiro, enviador
):
    resposta = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["avisos"] == []
    assert corpo["status"] == "recebida"
    assert enviador.enviadas == []


def test_modo_destinatario_primeiro_avisa_so_o_destinatario(
    client, headers_admin, novo_usuario, enviador
):
    condominio = client.post(
        "/condominios",
        json={"nome": "Residencial Discreto", "modo_aviso": "destinatario_primeiro"},
        headers=headers_admin,
    ).json()
    unidade = client.post(
        f"/condominios/{condominio['id']}/unidades",
        json={"andar": 3, "numero": "301"},
        headers=headers_admin,
    ).json()
    ana = cadastrar_morador(
        client, condominio["id"], unidade["id"], "Ana", "83988880000", headers_admin
    )
    cadastrar_morador(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
    )
    porteiro = novo_usuario(condominio["id"], "porteiro", "porteiro.discreto")

    corpo = registrar(
        client,
        condominio["id"],
        porteiro,
        unidade_id=unidade["id"],
        destinatario_id=ana["id"],
    ).json()

    assert corpo["avisos"] == [{"morador": "Ana", "status": "enviada"}]
    assert [telefone for telefone, _ in enviador.enviadas] == [TEL_ANA]


def test_sem_o_simulador_o_aviso_falha_de_forma_honesta(
    client, condominio, unidade, moradores, headers_porteiro, monkeypatch
):
    # Volta ao canal de envio de verdade, com o simulador desligado
    app.dependency_overrides.pop(obter_enviador)
    monkeypatch.setattr(settings, "simulador_ativo", False)

    resposta = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    )

    # A encomenda é registrada, mas ninguém foi avisado, e o sistema diz isso
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert [a["status"] for a in corpo["avisos"]] == ["falhou", "falhou"]
    assert corpo["status"] == "recebida"
    assert corpo["avisada_em"] is None