"""Testes da confirmação de retirada e do ciclo completo da encomenda."""
import itertools
import secrets

import pytest

# Cada usuário precisa de um login único; o contador evita repetição
_logins = itertools.count(1)

@pytest.fixture(autouse=True)
def _autenticado_como_admin(client, headers_admin):
    """Ponte temporária: as rotas de cadastro agora exigem login.

    Estes testes serão reescritos quando as rotas de encomenda também
    passarem a exigir o porteiro.
    """
    client.headers.update(headers_admin)


def registrar(client, condominio_id, **campos):
    """Atalho para registrar uma encomenda nos testes."""
    return client.post(f"/condominios/{condominio_id}/encomendas", json=campos)


def conferir(client, condominio_id, codigo):
    """Atalho para conferir a encomenda de um código de retirada."""
    return client.get(f"/condominios/{condominio_id}/encomendas/codigo/{codigo}")


def retirar(client, condominio_id, codigo, **corpo):
    """Atalho para confirmar a retirada de um código."""
    return client.post(
        f"/condominios/{condominio_id}/encomendas/codigo/{codigo}/retirada",
        json=corpo,
    )


def cadastrar_unidade(client, condominio_id, numero):
    """Atalho para cadastrar uma unidade nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/unidades",
        json={"andar": 9, "numero": numero},
    ).json()


def cadastrar_morador(client, condominio_id, unidade_id, nome):
    """Atalho para cadastrar um morador nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/moradores",
        json={"unidade_id": unidade_id, "nome": nome, "telefone": "83999990000"},
    ).json()


def cadastrar_usuario(client, condominio_id, nome, papel):
    """Atalho para cadastrar um usuário nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/usuarios",
        json={
            "nome": nome,
            "papel": papel,
            "login": f"usuario{next(_logins)}",
            "senha": "senha-de-teste-123",
        },
    ).json()


@pytest.fixture()
def porteiro(client, condominio):
    """Um porteiro cadastrado no primeiro condomínio."""
    return cadastrar_usuario(client, condominio["id"], "Seu José", "porteiro")


@pytest.fixture()
def morador(client, condominio, unidade):
    """A Maria, moradora da unidade 901."""
    return cadastrar_morador(client, condominio["id"], unidade["id"], "Maria")


@pytest.fixture()
def encomenda(client, condominio, unidade):
    """Uma encomenda aberta na unidade 901."""
    return registrar(client, condominio["id"], unidade_id=unidade["id"]).json()


def test_confirma_retirada_por_morador(
    client, condominio, encomenda, porteiro, morador
):
    resposta = retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        porteiro_id=porteiro["id"],
        retirado_por_morador_id=morador["id"],
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["encomenda_id"] == encomenda["id"]
    assert corpo["porteiro_id"] == porteiro["id"]
    assert corpo["retirado_por_morador_id"] == morador["id"]
    assert corpo["retirado_por_nome"] is None
    assert corpo["retirada_em"]


def test_confirma_retirada_por_terceiro(client, condominio, encomenda, porteiro):
    resposta = retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        porteiro_id=porteiro["id"],
        retirado_por_nome="Vizinho do 902",
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["retirado_por_morador_id"] is None
    assert corpo["retirado_por_nome"] == "Vizinho do 902"


def test_encomenda_retirada_sai_das_abertas_e_fica_no_historico(
    client, condominio, encomenda, porteiro
):
    retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        porteiro_id=porteiro["id"],
        retirado_por_nome="Vizinho",
    )

    url = f"/condominios/{condominio['id']}/encomendas"
    abertas = client.get(url).json()
    historico = client.get(url, params={"apenas_abertas": False}).json()

    assert abertas == []
    assert [e["status"] for e in historico] == ["retirada"]


def test_nao_retira_a_mesma_encomenda_duas_vezes(
    client, condominio, encomenda, porteiro
):
    corpo = {"porteiro_id": porteiro["id"], "retirado_por_nome": "Vizinho"}

    primeira = retirar(client, condominio["id"], encomenda["codigo_retirada"], **corpo)
    segunda = retirar(client, condominio["id"], encomenda["codigo_retirada"], **corpo)

    assert primeira.status_code == 201
    assert segunda.status_code == 404


def test_codigo_retirado_deixa_de_valer_na_conferencia(
    client, condominio, encomenda, porteiro
):
    retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        porteiro_id=porteiro["id"],
        retirado_por_nome="Vizinho",
    )

    resposta = conferir(client, condominio["id"], encomenda["codigo_retirada"])

    assert resposta.status_code == 404


def test_exige_exatamente_um_retirante(
    client, condominio, encomenda, porteiro, morador
):
    sem_ninguem = {"porteiro_id": porteiro["id"]}
    com_os_dois = {
        "porteiro_id": porteiro["id"],
        "retirado_por_morador_id": morador["id"],
        "retirado_por_nome": "Vizinho",
    }

    for corpo in (sem_ninguem, com_os_dois):
        resposta = retirar(
            client, condominio["id"], encomenda["codigo_retirada"], **corpo
        )
        assert resposta.status_code == 422

    # Nenhuma das tentativas retirou a encomenda
    assert conferir(client, condominio["id"], encomenda["codigo_retirada"]).status_code == 200


def test_so_porteiro_confirma_retirada(client, condominio, encomenda, morador):
    sindico = cadastrar_usuario(client, condominio["id"], "Sandra", "sindico")

    resposta = retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        porteiro_id=sindico["id"],
        retirado_por_morador_id=morador["id"],
    )

    assert resposta.status_code == 404


def test_rejeita_porteiro_de_outro_condominio(
    client, condominio, encomenda, morador, outro_condominio
):
    porteiro_do_outro = cadastrar_usuario(
        client, outro_condominio["id"], "Seu Paulo", "porteiro"
    )

    resposta = retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        porteiro_id=porteiro_do_outro["id"],
        retirado_por_morador_id=morador["id"],
    )

    assert resposta.status_code == 404


def test_rejeita_porteiro_inexistente(client, condominio, encomenda, morador):
    resposta = retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        porteiro_id=999,
        retirado_por_morador_id=morador["id"],
    )

    assert resposta.status_code == 404


def test_rejeita_morador_de_outra_unidade_e_nao_altera_nada(
    client, condominio, encomenda, porteiro
):
    outra = cadastrar_unidade(client, condominio["id"], "902")
    vizinho = cadastrar_morador(client, condominio["id"], outra["id"], "Carlos")

    resposta = retirar(
        client,
        condominio["id"],
        encomenda["codigo_retirada"],
        porteiro_id=porteiro["id"],
        retirado_por_morador_id=vizinho["id"],
    )

    assert resposta.status_code == 404
    # A recusa não deixou nada pela metade: a encomenda continua aberta
    assert conferir(client, condominio["id"], encomenda["codigo_retirada"]).status_code == 200


def test_codigo_inexistente_devolve_404(client, condominio, porteiro):
    # Sem nenhuma encomenda cadastrada, o código 0000 não pode existir
    resposta = retirar(
        client,
        condominio["id"],
        "0000",
        porteiro_id=porteiro["id"],
        retirado_por_nome="Vizinho",
    )

    assert resposta.status_code == 404


def test_codigo_de_outro_condominio_nao_retira(
    client, condominio, encomenda, outro_condominio
):
    porteiro_do_outro = cadastrar_usuario(
        client, outro_condominio["id"], "Seu Paulo", "porteiro"
    )

    resposta = retirar(
        client,
        outro_condominio["id"],
        encomenda["codigo_retirada"],
        porteiro_id=porteiro_do_outro["id"],
        retirado_por_nome="Teste",
    )

    assert resposta.status_code == 404
    # A encomenda do primeiro condomínio continua aberta
    assert conferir(client, condominio["id"], encomenda["codigo_retirada"]).status_code == 200


def test_rejeita_codigo_com_formato_invalido(client, condominio, porteiro):
    for codigo in ["12a4", "123", "12345"]:
        resposta = retirar(
            client,
            condominio["id"],
            codigo,
            porteiro_id=porteiro["id"],
            retirado_por_nome="Vizinho",
        )

        assert resposta.status_code == 422


def test_ciclo_completo_registrar_conferir_retirar(
    client, condominio, unidade, porteiro, morador
):
    url = f"/condominios/{condominio['id']}/encomendas"

    # 1. O porteiro registra a chegada
    encomenda = registrar(
        client,
        condominio["id"],
        unidade_id=unidade["id"],
        destinatario_id=morador["id"],
        transportadora="Correios",
    ).json()
    codigo = encomenda["codigo_retirada"]

    # 2. A encomenda aparece entre as abertas
    assert [e["id"] for e in client.get(url).json()] == [encomenda["id"]]

    # 3. O morador diz o código e o porteiro confere
    conferencia = conferir(client, condominio["id"], codigo)
    assert conferencia.status_code == 200
    assert conferencia.json()["destinatario"] == "Maria"

    # 4. O porteiro entrega e confirma
    retirada = retirar(
        client,
        condominio["id"],
        codigo,
        porteiro_id=porteiro["id"],
        retirado_por_morador_id=morador["id"],
    )
    assert retirada.status_code == 201

    # 5. A encomenda sai das abertas, o código deixa de valer e o histórico guarda
    assert client.get(url).json() == []
    assert conferir(client, condominio["id"], codigo).status_code == 404
    historico = client.get(url, params={"apenas_abertas": False}).json()
    assert [e["status"] for e in historico] == ["retirada"]


def test_codigo_volta_a_ficar_livre_depois_da_retirada(
    client, condominio, unidade, porteiro, monkeypatch
):
    # Força o sorteio a devolver sempre 4363, para provocar a colisão de propósito
    monkeypatch.setattr(secrets, "randbelow", lambda limite: 4363)

    primeira = registrar(client, condominio["id"], unidade_id=unidade["id"])
    assert primeira.json()["codigo_retirada"] == "4363"

    # Com o 4363 ocupado e o sorteio sempre repetindo, não há código livre
    bloqueada = registrar(client, condominio["id"], unidade_id=unidade["id"])
    assert bloqueada.status_code == 409

    retirar(
        client,
        condominio["id"],
        "4363",
        porteiro_id=porteiro["id"],
        retirado_por_nome="Vizinho",
    )

    # Retirada a primeira, o código volta a ficar livre
    segunda = registrar(client, condominio["id"], unidade_id=unidade["id"])
    assert segunda.status_code == 201
    assert segunda.json()["codigo_retirada"] == "4363"