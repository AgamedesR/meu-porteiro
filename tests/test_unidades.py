"""Testes das rotas de unidade e das permissões sobre elas."""


def cadastrar(client, condominio_id, headers, numero="901", andar=9):
    """Atalho para cadastrar uma unidade nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/unidades",
        json={"andar": andar, "numero": numero},
        headers=headers,
    )


def test_admin_cria_unidade(client, condominio, headers_admin):
    resposta = cadastrar(client, condominio["id"], headers_admin)

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["condominio_id"] == condominio["id"]
    assert corpo["numero"] == "901"


def test_sindico_cria_unidade_no_proprio_predio(client, condominio, headers_sindico):
    resposta = cadastrar(client, condominio["id"], headers_sindico)

    assert resposta.status_code == 201


def test_porteiro_nao_cria_unidade(client, condominio, headers_porteiro):
    resposta = cadastrar(client, condominio["id"], headers_porteiro)

    assert resposta.status_code == 403


def test_sindico_nao_cria_unidade_em_outro_predio(
    client, outro_condominio, headers_sindico
):
    resposta = cadastrar(client, outro_condominio["id"], headers_sindico)

    # O mesmo 404 de um prédio inexistente: não revela que ele existe
    assert resposta.status_code == 404


def test_sem_login_devolve_401(client, condominio):
    resposta = client.post(
        f"/condominios/{condominio['id']}/unidades",
        json={"andar": 9, "numero": "901"},
    )

    assert resposta.status_code == 401


def test_recusa_numero_repetido_no_mesmo_condominio(
    client, condominio, unidade, headers_admin
):
    resposta = cadastrar(client, condominio["id"], headers_admin, numero="901")

    assert resposta.status_code == 409


def test_aceita_mesmo_numero_em_outro_condominio(client, unidade, unidade_do_outro):
    # As duas fixtures já cadastraram a 901, cada uma no seu prédio
    assert unidade["numero"] == unidade_do_outro["numero"] == "901"
    assert unidade["condominio_id"] != unidade_do_outro["condominio_id"]


def test_condominio_inexistente_devolve_404(client, headers_admin):
    # O admin passa pela conferência de prédio; quem responde 404 é o service
    resposta = cadastrar(client, 999, headers_admin)

    assert resposta.status_code == 404


def test_rejeita_andar_negativo(client, condominio, headers_admin):
    resposta = cadastrar(client, condominio["id"], headers_admin, numero="X", andar=-1)

    assert resposta.status_code == 422


def test_lista_so_as_unidades_do_proprio_condominio(
    client, condominio, unidade, unidade_do_outro, headers_admin, headers_sindico
):
    cadastrar(client, condominio["id"], headers_admin, numero="902")

    resposta = client.get(
        f"/condominios/{condominio['id']}/unidades", headers=headers_sindico
    )

    numeros = [u["numero"] for u in resposta.json()]
    assert numeros == ["901", "902"]


def test_porteiro_pode_listar_unidades(client, condominio, unidade, headers_porteiro):
    resposta = client.get(
        f"/condominios/{condominio['id']}/unidades", headers=headers_porteiro
    )

    assert resposta.status_code == 200
    assert [u["numero"] for u in resposta.json()] == ["901"]


def test_porteiro_nao_lista_unidades_de_outro_predio(
    client, outro_condominio, headers_porteiro
):
    resposta = client.get(
        f"/condominios/{outro_condominio['id']}/unidades", headers=headers_porteiro
    )

    assert resposta.status_code == 404