"""Testes das rotas de encomenda."""
import pytest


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


def cadastrar_unidade(client, condominio_id, numero):
    """Atalho para cadastrar uma unidade nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/unidades",
        json={"andar": 9, "numero": numero},
    ).json()


def cadastrar_morador(client, condominio_id, unidade_id, nome="Maria"):
    """Atalho para cadastrar um morador nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/moradores",
        json={"unidade_id": unidade_id, "nome": nome, "telefone": "83999990000"},
    ).json()


def test_registra_encomenda_com_codigo_de_4_digitos(client, condominio, unidade):
    resposta = registrar(
        client, condominio["id"], unidade_id=unidade["id"], transportadora="Correios"
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["status"] == "recebida"
    assert corpo["avisada_em"] is None
    assert len(corpo["codigo_retirada"]) == 4
    assert corpo["codigo_retirada"].isdigit()


def test_registra_com_destinatario_da_unidade(client, condominio, unidade):
    morador = cadastrar_morador(client, condominio["id"], unidade["id"])

    resposta = registrar(
        client, condominio["id"], unidade_id=unidade["id"], destinatario_id=morador["id"]
    )

    assert resposta.status_code == 201
    assert resposta.json()["destinatario_id"] == morador["id"]


def test_destinatario_inexistente_devolve_404(client, condominio, unidade):
    # O Swagger sugere destinatario_id=0; o zero conta como informado, e nao
    # como vazio, por isso a conferencia precisa rodar
    resposta = registrar(
        client, condominio["id"], unidade_id=unidade["id"], destinatario_id=0
    )

    assert resposta.status_code == 404


def test_rejeita_destinatario_de_outra_unidade(client, condominio, unidade):
    outra = cadastrar_unidade(client, condominio["id"], "902")
    morador_da_outra = cadastrar_morador(client, condominio["id"], outra["id"])

    resposta = registrar(
        client,
        condominio["id"],
        unidade_id=unidade["id"],
        destinatario_id=morador_da_outra["id"],
    )

    assert resposta.status_code == 404


def test_nao_registra_em_unidade_de_outro_condominio(
    client, condominio, unidade_do_outro
):
    resposta = registrar(client, condominio["id"], unidade_id=unidade_do_outro["id"])

    assert resposta.status_code == 404


def test_condominio_inexistente_devolve_404(client):
    resposta = registrar(client, 999, unidade_id=1)

    assert resposta.status_code == 404


def test_ignora_status_enviado_pelo_cliente(client, condominio, unidade):
    resposta = registrar(
        client,
        condominio["id"],
        unidade_id=unidade["id"],
        status="retirada",
        codigo_retirada="0000",
    )

    assert resposta.status_code == 201
    assert resposta.json()["status"] == "recebida"


def test_codigos_das_encomendas_abertas_nao_se_repetem(client, condominio, unidade):
    codigos = [
        registrar(client, condominio["id"], unidade_id=unidade["id"]).json()[
            "codigo_retirada"
        ]
        for _ in range(30)
    ]

    assert len(set(codigos)) == 30


def test_lista_so_as_encomendas_do_proprio_condominio(
    client, condominio, unidade, outro_condominio, unidade_do_outro
):
    registrar(client, condominio["id"], unidade_id=unidade["id"])
    registrar(client, outro_condominio["id"], unidade_id=unidade_do_outro["id"])

    resposta = client.get(f"/condominios/{condominio['id']}/encomendas")

    assert len(resposta.json()) == 1
    assert resposta.json()[0]["condominio_id"] == condominio["id"]


def test_lista_mais_recentes_primeiro(client, condominio, unidade):
    primeira = registrar(client, condominio["id"], unidade_id=unidade["id"]).json()
    segunda = registrar(client, condominio["id"], unidade_id=unidade["id"]).json()

    resposta = client.get(f"/condominios/{condominio['id']}/encomendas")

    ids = [e["id"] for e in resposta.json()]
    assert ids == [segunda["id"], primeira["id"]]


def test_filtra_por_unidade(client, condominio, unidade):
    outra = cadastrar_unidade(client, condominio["id"], "902")
    registrar(client, condominio["id"], unidade_id=unidade["id"])
    registrar(client, condominio["id"], unidade_id=outra["id"])

    resposta = client.get(
        f"/condominios/{condominio['id']}/encomendas",
        params={"unidade_id": outra["id"]},
    )

    assert [e["unidade_id"] for e in resposta.json()] == [outra["id"]]


def conferir(client, condominio_id, codigo):
    """Atalho para consultar a encomenda de um código de retirada."""
    return client.get(f"/condominios/{condominio_id}/encomendas/codigo/{codigo}")


def test_confere_encomenda_pelo_codigo(client, condominio, unidade):
    maria = cadastrar_morador(client, condominio["id"], unidade["id"], "Maria")
    cadastrar_morador(client, condominio["id"], unidade["id"], "Ana")
    encomenda = registrar(
        client,
        condominio["id"],
        unidade_id=unidade["id"],
        destinatario_id=maria["id"],
        transportadora="Correios",
    ).json()

    resposta = conferir(client, condominio["id"], encomenda["codigo_retirada"])

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["numero"] == "901"
    assert corpo["andar"] == 9
    assert corpo["destinatario"] == "Maria"
    assert corpo["transportadora"] == "Correios"
    assert [m["nome"] for m in corpo["moradores"]] == ["Ana", "Maria"]


def test_conferencia_nao_expoe_telefones(client, condominio, unidade):
    cadastrar_morador(client, condominio["id"], unidade["id"])
    encomenda = registrar(client, condominio["id"], unidade_id=unidade["id"]).json()

    corpo = conferir(client, condominio["id"], encomenda["codigo_retirada"]).json()

    assert all("telefone" not in m for m in corpo["moradores"])


def test_usa_o_nome_da_etiqueta_quando_nao_ha_destinatario_cadastrado(
    client, condominio, unidade
):
    encomenda = registrar(
        client,
        condominio["id"],
        unidade_id=unidade["id"],
        destinatario_nome="Joana (etiqueta)",
    ).json()

    corpo = conferir(client, condominio["id"], encomenda["codigo_retirada"]).json()

    assert corpo["destinatario"] == "Joana (etiqueta)"


def test_codigo_inexistente_devolve_404(client, condominio):
    resposta = conferir(client, condominio["id"], "0000")

    assert resposta.status_code == 404


def test_codigo_de_outro_condominio_nao_e_encontrado(
    client, condominio, unidade, outro_condominio
):
    encomenda = registrar(client, condominio["id"], unidade_id=unidade["id"]).json()

    resposta = conferir(client, outro_condominio["id"], encomenda["codigo_retirada"])

    assert resposta.status_code == 404


def test_rejeita_codigo_com_formato_invalido(client, condominio):
    # Sem o Swagger no meio, quem barra e o proprio servidor
    for codigo in ["12a4", "123", "12345"]:
        resposta = conferir(client, condominio["id"], codigo)

        assert resposta.status_code == 422