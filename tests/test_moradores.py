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


def test_porteiro_nao_lista_moradores_com_telefone(
    client, condominio, unidade, headers_admin, headers_porteiro
):
    cadastrar(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
    )

    resposta = client.get(
        f"/condominios/{condominio['id']}/moradores", headers=headers_porteiro
    )

    assert resposta.status_code == 403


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


def definir_ativo(client, condominio_id, morador_id, ativo, headers):
    """Atalho para ligar ou desligar o cadastro de um morador."""
    return client.patch(
        f"/condominios/{condominio_id}/moradores/{morador_id}",
        json={"ativo": ativo},
        headers=headers,
    )


def test_sindico_desativa_morador_e_ele_some_da_lista_padrao(
    client, condominio, unidade, headers_admin, headers_sindico
):
    maria = cadastrar(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
    ).json()

    resposta = definir_ativo(client, condominio["id"], maria["id"], False, headers_sindico)

    url = f"/condominios/{condominio['id']}/moradores"
    ativos = client.get(url, headers=headers_sindico).json()
    todos = client.get(url, params={"apenas_ativos": False}, headers=headers_sindico).json()
    assert resposta.status_code == 200
    assert resposta.json()["ativo"] is False
    assert ativos == []
    assert [m["nome"] for m in todos] == ["Maria"]


def test_reativa_morador(client, condominio, unidade, headers_admin, headers_sindico):
    maria = cadastrar(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
    ).json()
    definir_ativo(client, condominio["id"], maria["id"], False, headers_sindico)

    resposta = definir_ativo(client, condominio["id"], maria["id"], True, headers_sindico)

    assert resposta.status_code == 200
    assert resposta.json()["ativo"] is True


def test_morador_desativado_nao_pode_ser_destinatario(
    client, condominio, unidade, headers_admin, headers_porteiro
):
    maria = cadastrar(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
    ).json()
    definir_ativo(client, condominio["id"], maria["id"], False, headers_admin)

    resposta = client.post(
        f"/condominios/{condominio['id']}/encomendas",
        json={"unidade_id": unidade["id"], "destinatario_id": maria["id"]},
        headers=headers_porteiro,
    )

    assert resposta.status_code == 404


def test_porteiro_nao_altera_morador(
    client, condominio, unidade, headers_admin, headers_porteiro
):
    maria = cadastrar(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
    ).json()

    resposta = definir_ativo(client, condominio["id"], maria["id"], False, headers_porteiro)

    assert resposta.status_code == 403


def test_sindico_nao_altera_morador_de_outro_predio(
    client,
    condominio,
    outro_condominio,
    unidade_do_outro,
    headers_admin,
    headers_sindico,
):
    alheio = cadastrar(
        client,
        outro_condominio["id"],
        unidade_do_outro["id"],
        "Carlos",
        "83955550000",
        headers_admin,
    ).json()

    pelo_proprio_predio = definir_ativo(
        client, condominio["id"], alheio["id"], False, headers_sindico
    )
    pelo_predio_alheio = definir_ativo(
        client, outro_condominio["id"], alheio["id"], False, headers_sindico
    )

    assert pelo_proprio_predio.status_code == 404
    assert pelo_predio_alheio.status_code == 404


def moradores_da_unidade(client, condominio_id, unidade_id, headers):
    """Atalho para a lista de moradores de uma unidade (sem telefone)."""
    return client.get(
        f"/condominios/{condominio_id}/unidades/{unidade_id}/moradores",
        headers=headers,
    )


def test_porteiro_lista_moradores_da_unidade_sem_telefone(
    client, condominio, unidade, headers_admin, headers_porteiro
):
    cadastrar(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
    )

    resposta = moradores_da_unidade(
        client, condominio["id"], unidade["id"], headers_porteiro
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert [m["nome"] for m in corpo] == ["Maria"]
    assert all("telefone" not in m for m in corpo)


def test_moradores_da_unidade_so_ativos_em_ordem_alfabetica(
    client, condominio, unidade, headers_admin, headers_porteiro
):
    for nome, tel in [("Pedro", "83966660000"), ("Ana", "83977770000")]:
        cadastrar(client, condominio["id"], unidade["id"], nome, tel, headers_admin)
    zeca = cadastrar(
        client, condominio["id"], unidade["id"], "Zeca", "83944440000", headers_admin
    ).json()
    definir_ativo(client, condominio["id"], zeca["id"], False, headers_admin)

    resposta = moradores_da_unidade(
        client, condominio["id"], unidade["id"], headers_porteiro
    )

    assert [m["nome"] for m in resposta.json()] == ["Ana", "Pedro"]


def test_moradores_de_unidade_de_outro_predio_devolve_404(
    client, condominio, unidade_do_outro, headers_porteiro
):
    resposta = moradores_da_unidade(
        client, condominio["id"], unidade_do_outro["id"], headers_porteiro
    )

    assert resposta.status_code == 404


def test_sindico_tambem_lista_moradores_da_unidade(
    client, condominio, unidade, headers_sindico
):
    resposta = moradores_da_unidade(
        client, condominio["id"], unidade["id"], headers_sindico
    )

    assert resposta.status_code == 200