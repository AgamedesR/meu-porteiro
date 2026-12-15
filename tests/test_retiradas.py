"""Testes da confirmação de retirada e do ciclo completo da encomenda.

Só o porteiro do condomínio confirma retiradas, e o porteiro registrado
na retirada é sempre quem está logado.
"""
import secrets

import pytest


def registrar(client, condominio_id, headers, **campos):
    """Atalho para registrar uma encomenda nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/encomendas", json=campos, headers=headers
    )


def conferir(client, condominio_id, codigo, headers):
    """Atalho para conferir a encomenda de um código de retirada."""
    return client.get(
        f"/condominios/{condominio_id}/encomendas/codigo/{codigo}", headers=headers
    )


def retirar(client, condominio_id, codigo, headers, **corpo):
    """Atalho para confirmar a retirada de um código."""
    return client.post(
        f"/condominios/{condominio_id}/encomendas/codigo/{codigo}/retirada",
        json=corpo,
        headers=headers,
    )


def cadastrar_unidade(client, condominio_id, numero, headers):
    """Atalho para cadastrar uma unidade nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/unidades",
        json={"andar": 9, "numero": numero},
        headers=headers,
    ).json()


def cadastrar_morador(client, condominio_id, unidade_id, nome, headers):
    """Atalho para cadastrar um morador nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/moradores",
        json={"unidade_id": unidade_id, "nome": nome, "telefone": "83999990000"},
        headers=headers,
    ).json()


@pytest.fixture()
def morador(client, condominio, unidade, headers_admin):
    """A Maria, moradora da unidade 901."""
    return cadastrar_morador(
        client, condominio["id"], unidade["id"], "Maria", headers_admin
    )


@pytest.fixture()
def encomenda(client, condominio, unidade, headers_porteiro, codigo_da_encomenda):
    """Uma encomenda aberta na unidade 901, com o código lido do banco.

    A API não devolve o código (só o morador o conhece). O teste o lê por
    dentro para fazer o papel do morador que o diz ao porteiro.
    """
    corpo = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()
    return {**corpo, "codigo_retirada": codigo_da_encomenda(corpo["id"])}


def test_confirma_retirada_por_morador(
    client, condominio, encomenda, porteiro, morador, headers_porteiro
):
    resposta = retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        headers_porteiro,
        retirado_por_morador_id=morador["id"],
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["encomenda_id"] == encomenda["id"]
    assert corpo["porteiro_id"] == porteiro["id"]
    assert corpo["retirado_por_morador_id"] == morador["id"]
    assert corpo["retirado_por_nome"] is None
    assert corpo["retirada_em"]


def test_confirma_retirada_por_terceiro(
    client, condominio, encomenda, headers_porteiro
):
    resposta = retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        headers_porteiro,
        retirado_por_nome="Vizinho do 902",
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["retirado_por_morador_id"] is None
    assert corpo["retirado_por_nome"] == "Vizinho do 902"


def test_encomenda_retirada_sai_das_abertas_e_fica_no_historico(
    client, condominio, encomenda, headers_porteiro
):
    retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        headers_porteiro,
        retirado_por_nome="Vizinho",
    )

    url = f"/condominios/{condominio['id']}/encomendas"
    abertas = client.get(url, headers=headers_porteiro).json()
    historico = client.get(
        url, params={"apenas_abertas": False}, headers=headers_porteiro
    ).json()

    assert abertas == []
    assert [e["status"] for e in historico] == ["retirada"]


def test_nao_retira_a_mesma_encomenda_duas_vezes(
    client, condominio, encomenda, headers_porteiro
):
    codigo = encomenda["codigo_retirada"]

    primeira = retirar(
        client, condominio["id"], codigo, headers_porteiro, retirado_por_nome="Vizinho"
    )
    segunda = retirar(
        client, condominio["id"], codigo, headers_porteiro, retirado_por_nome="Vizinho"
    )

    assert primeira.status_code == 201
    assert segunda.status_code == 404


def test_codigo_retirado_deixa_de_valer_na_conferencia(
    client, condominio, encomenda, headers_porteiro
):
    codigo = encomenda["codigo_retirada"]
    retirar(
        client, condominio["id"], codigo, headers_porteiro, retirado_por_nome="Vizinho"
    )

    resposta = conferir(client, condominio["id"], codigo, headers_porteiro)

    assert resposta.status_code == 404


def test_exige_exatamente_um_retirante(
    client, condominio, encomenda, morador, headers_porteiro
):
    codigo = encomenda["codigo_retirada"]

    sem_ninguem = retirar(client, condominio["id"], codigo, headers_porteiro)
    com_os_dois = retirar(
        client,
        condominio["id"],
        codigo,
        headers_porteiro,
        retirado_por_morador_id=morador["id"],
        retirado_por_nome="Vizinho",
    )

    assert sem_ninguem.status_code == 422
    assert com_os_dois.status_code == 422
    # Nenhuma das tentativas retirou a encomenda
    assert conferir(client, condominio["id"], codigo, headers_porteiro).status_code == 200


def test_ignora_o_porteiro_enviado_no_corpo(
    client, condominio, encomenda, porteiro, headers_porteiro
):
    resposta = retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        headers_porteiro,
        porteiro_id=999,
        retirado_por_nome="Vizinho",
    )

    # O histórico registra quem está logado, e não quem o corpo disser
    assert resposta.status_code == 201
    assert resposta.json()["porteiro_id"] == porteiro["id"]


def test_sindico_nao_confirma_retirada(
    client, condominio, encomenda, headers_sindico, headers_porteiro
):
    codigo = encomenda["codigo_retirada"]

    resposta = retirar(
        client, condominio["id"], codigo, headers_sindico, retirado_por_nome="Vizinho"
    )

    assert resposta.status_code == 403
    assert conferir(client, condominio["id"], codigo, headers_porteiro).status_code == 200


def test_admin_nao_confirma_retirada(
    client, condominio, encomenda, headers_admin, headers_porteiro
):
    codigo = encomenda["codigo_retirada"]

    resposta = retirar(
        client, condominio["id"], codigo, headers_admin, retirado_por_nome="Vizinho"
    )

    assert resposta.status_code == 403
    assert conferir(client, condominio["id"], codigo, headers_porteiro).status_code == 200


def test_porteiro_de_outro_condominio_nao_confirma(
    client, condominio, encomenda, outro_condominio, headers_porteiro, novo_usuario
):
    porteiro_do_outro = novo_usuario(
        outro_condominio["id"], "porteiro", "porteiro.do.outro"
    )
    codigo = encomenda["codigo_retirada"]

    resposta = retirar(
        client, condominio["id"], codigo, porteiro_do_outro, retirado_por_nome="Teste"
    )

    assert resposta.status_code == 404
    assert conferir(client, condominio["id"], codigo, headers_porteiro).status_code == 200


def test_sem_login_devolve_401(client, condominio, encomenda):
    resposta = client.post(
        f"/condominios/{condominio['id']}/encomendas/codigo/"
        f"{encomenda['codigo_retirada']}/retirada",
        json={"retirado_por_nome": "Vizinho"},
    )

    assert resposta.status_code == 401


def test_rejeita_morador_de_outra_unidade_e_nao_altera_nada(
    client, condominio, encomenda, headers_admin, headers_porteiro
):
    outra = cadastrar_unidade(client, condominio["id"], "902", headers_admin)
    vizinho = cadastrar_morador(
        client, condominio["id"], outra["id"], "Carlos", headers_admin
    )
    codigo = encomenda["codigo_retirada"]

    resposta = retirar(
        client,
        condominio["id"],
        codigo,
        headers_porteiro,
        retirado_por_morador_id=vizinho["id"],
    )

    assert resposta.status_code == 404
    # A recusa não deixou nada pela metade: a encomenda continua aberta
    assert conferir(client, condominio["id"], codigo, headers_porteiro).status_code == 200


def test_codigo_inexistente_devolve_404(client, condominio, headers_porteiro):
    # Sem nenhuma encomenda cadastrada, o código 0000 não pode existir
    resposta = retirar(
        client, condominio["id"], "0000", headers_porteiro, retirado_por_nome="Vizinho"
    )

    assert resposta.status_code == 404


def test_codigo_de_outro_condominio_nao_retira(
    client, condominio, encomenda, outro_condominio, headers_porteiro, novo_usuario
):
    porteiro_do_outro = novo_usuario(
        outro_condominio["id"], "porteiro", "porteiro.do.outro"
    )
    codigo = encomenda["codigo_retirada"]

    resposta = retirar(
        client,
        outro_condominio["id"],
        codigo,
        porteiro_do_outro,
        retirado_por_nome="Teste",
    )

    assert resposta.status_code == 404
    # A encomenda do primeiro condomínio continua aberta
    assert conferir(client, condominio["id"], codigo, headers_porteiro).status_code == 200


def test_rejeita_codigo_com_formato_invalido(client, condominio, headers_porteiro):
    for codigo in ["12a4", "123", "12345"]:
        resposta = retirar(
            client,
            condominio["id"],
            codigo,
            headers_porteiro,
            retirado_por_nome="Vizinho",
        )

        assert resposta.status_code == 422


def test_ciclo_completo_registrar_conferir_retirar(
    client, condominio, unidade, morador, headers_porteiro, codigo_da_encomenda
):
    url = f"/condominios/{condominio['id']}/encomendas"

    # 1. O porteiro registra a chegada
    encomenda = registrar(
        client,
        condominio["id"],
        headers_porteiro,
        unidade_id=unidade["id"],
        destinatario_id=morador["id"],
        transportadora="Correios",
    ).json()
    # O código chega ao morador por mensagem; aqui o lemos do banco
    codigo = codigo_da_encomenda(encomenda["id"])

    # 2. A encomenda aparece entre as abertas
    assert [e["id"] for e in client.get(url, headers=headers_porteiro).json()] == [
        encomenda["id"]
    ]

    # 3. O morador diz o código e o porteiro confere
    conferencia = conferir(client, condominio["id"], codigo, headers_porteiro)
    assert conferencia.status_code == 200
    assert conferencia.json()["destinatario"] == "Maria"

    # 4. O porteiro entrega e confirma
    retirada = retirar(
        client,
        condominio["id"],
        codigo,
        headers_porteiro,
        retirado_por_morador_id=morador["id"],
    )
    assert retirada.status_code == 201

    # 5. A encomenda sai das abertas, o código deixa de valer e o histórico guarda
    assert client.get(url, headers=headers_porteiro).json() == []
    assert conferir(client, condominio["id"], codigo, headers_porteiro).status_code == 404
    historico = client.get(
        url, params={"apenas_abertas": False}, headers=headers_porteiro
    ).json()
    assert [e["status"] for e in historico] == ["retirada"]


def test_codigo_volta_a_ficar_livre_depois_da_retirada(
    client, condominio, unidade, headers_porteiro, monkeypatch, codigo_da_encomenda
):
    # Força o sorteio a devolver sempre 4363, para provocar a colisão de propósito
    monkeypatch.setattr(secrets, "randbelow", lambda limite: 4363)

    primeira = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    )
    assert codigo_da_encomenda(primeira.json()["id"]) == "4363"

    # Com o 4363 ocupado e o sorteio sempre repetindo, não há código livre
    bloqueada = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    )
    assert bloqueada.status_code == 409

    retirar(
        client, condominio["id"], "4363", headers_porteiro, retirado_por_nome="Vizinho"
    )

    # Retirada a primeira, o código volta a ficar livre
    segunda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    )
    assert segunda.status_code == 201
    assert codigo_da_encomenda(segunda.json()["id"]) == "4363"