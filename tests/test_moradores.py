"""Testes das rotas de morador e das permissões sobre elas."""


def cadastrar(client, condominio_id, unidade_id, nome, telefone, headers):
    """Atalho para cadastrar um morador nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/moradores",
        json={"unidade_id": unidade_id, "nome": nome, "telefone": telefone},
        headers=headers,
    )


def test_cria_morador_e_guarda_so_os_digitos_do_telefone(
    client, condominio, unidade, headers_admin
):
    resposta = cadastrar(
        client, condominio["id"], unidade["id"], "Maria", "(83) 99999-0000", headers_admin
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["telefone"] == "83999990000"
    assert corpo["ativo"] is True


def test_aceita_telefone_com_codigo_do_pais(
    client, condominio, unidade, headers_admin
):
    resposta = cadastrar(
        client, condominio["id"], unidade["id"], "Ana", "+55 83 97777-0000", headers_admin
    )

    assert resposta.status_code == 201
    assert resposta.json()["telefone"] == "5583977770000"


def test_rejeita_telefone_curto(client, condominio, unidade, headers_admin):
    resposta = cadastrar(
        client, condominio["id"], unidade["id"], "Carlos", "123", headers_admin
    )

    assert resposta.status_code == 422


def test_lista_moradores_em_ordem_alfabetica(
    client, condominio, unidade, headers_admin, headers_sindico
):
    for nome, tel in [("Pedro", "83966660000"), ("Ana", "83977770000")]:
        cadastrar(client, condominio["id"], unidade["id"], nome, tel, headers_admin)

    resposta = client.get(
        f"/condominios/{condominio['id']}/moradores", headers=headers_sindico
    )

    assert [m["nome"] for m in resposta.json()] == ["Ana", "Pedro"]


def test_unidade_inexistente_devolve_404(client, condominio, headers_admin):
    resposta = cadastrar(
        client, condominio["id"], 999, "Carlos", "83955550000", headers_admin
    )

    assert resposta.status_code == 404


def test_nao_cadastra_morador_em_unidade_de_outro_condominio(
    client, condominio, unidade_do_outro, headers_admin
):
    resposta = cadastrar(
        client,
        condominio["id"],
        unidade_do_outro["id"],
        "Carlos",
        "83955550000",
        headers_admin,
    )

    assert resposta.status_code == 404


def test_condominio_nao_enxerga_moradores_de_outro(
    client, condominio, unidade, outro_condominio, headers_admin
):
    cadastrar(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
    )

    resposta = client.get(
        f"/condominios/{outro_condominio['id']}/moradores", headers=headers_admin
    )

    assert resposta.json() == []


def test_sindico_cadastra_morador_no_proprio_predio(
    client, condominio, unidade, headers_sindico
):
    resposta = cadastrar(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_sindico
    )

    assert resposta.status_code == 201


def test_porteiro_nao_cadastra_morador(client, condominio, unidade, headers_porteiro):
    resposta = cadastrar(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_porteiro
    )

    assert resposta.status_code == 403


def test_porteiro_pode_listar_moradores(
    client, condominio, unidade, headers_admin, headers_porteiro
):
    cadastrar(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
    )

    resposta = client.get(
        f"/condominios/{condominio['id']}/moradores", headers=headers_porteiro
    )

    assert resposta.status_code == 200
    assert [m["nome"] for m in resposta.json()] == ["Maria"]


def test_sem_login_devolve_401(client, condominio, unidade):
    listar = client.get(f"/condominios/{condominio['id']}/moradores")
    criar = client.post(
        f"/condominios/{condominio['id']}/moradores",
        json={"unidade_id": unidade["id"], "nome": "Maria", "telefone": "83999990000"},
    )

    assert listar.status_code == 401
    assert criar.status_code == 401


def test_sindico_nao_acessa_moradores_de_outro_predio(
    client, outro_condominio, unidade_do_outro, headers_sindico
):
    listar = client.get(
        f"/condominios/{outro_condominio['id']}/moradores", headers=headers_sindico
    )
    criar = cadastrar(
        client,
        outro_condominio["id"],
        unidade_do_outro["id"],
        "Maria",
        "83999990000",
        headers_sindico,
    )

    assert listar.status_code == 404
    assert criar.status_code == 404