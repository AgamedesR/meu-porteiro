"""Testes das rotas de usuário e das permissões sobre elas."""

SENHA = "senha-de-teste-123"


def cadastrar(client, condominio_id, nome, papel, login, headers, senha=SENHA):
    """Atalho para cadastrar um usuário nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/usuarios",
        json={"nome": nome, "papel": papel, "login": login, "senha": senha},
        headers=headers,
    )


def test_admin_cria_porteiro(client, condominio, headers_admin):
    resposta = cadastrar(
        client, condominio["id"], "Seu José", "porteiro", "seu.jose", headers_admin
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["papel"] == "porteiro"
    assert corpo["login"] == "seu.jose"
    assert corpo["condominio_id"] == condominio["id"]
    assert corpo["ativo"] is True
    # Nem a senha nem o hash saem da API
    assert "senha" not in corpo
    assert "senha_hash" not in corpo


def test_admin_cria_sindico(client, condominio, headers_admin):
    resposta = cadastrar(
        client, condominio["id"], "Sandra", "sindico", "sandra", headers_admin
    )

    assert resposta.status_code == 201
    assert resposta.json()["papel"] == "sindico"


def test_sindico_cria_porteiro_no_proprio_predio(client, condominio, headers_sindico):
    resposta = cadastrar(
        client, condominio["id"], "Seu José", "porteiro", "seu.jose", headers_sindico
    )

    assert resposta.status_code == 201


def test_sindico_nao_cria_sindico(client, condominio, headers_sindico):
    resposta = cadastrar(
        client, condominio["id"], "Outra", "sindico", "outra.sindica", headers_sindico
    )

    assert resposta.status_code == 403


def test_porteiro_nao_cria_usuario(client, condominio, headers_porteiro):
    resposta = cadastrar(
        client, condominio["id"], "Outro", "porteiro", "outro.porteiro", headers_porteiro
    )

    assert resposta.status_code == 403


def test_sindico_nao_cria_usuario_em_outro_predio(
    client, outro_condominio, headers_sindico
):
    resposta = cadastrar(
        client, outro_condominio["id"], "Seu José", "porteiro", "seu.jose", headers_sindico
    )

    assert resposta.status_code == 404


def test_normaliza_o_login(client, condominio, headers_admin):
    resposta = cadastrar(
        client, condominio["id"], "Seu José", "porteiro", "  Seu.Jose ", headers_admin
    )

    assert resposta.status_code == 201
    assert resposta.json()["login"] == "seu.jose"


def test_rejeita_login_repetido_ate_em_outro_condominio(
    client, condominio, outro_condominio, headers_admin
):
    cadastrar(
        client, condominio["id"], "Seu José", "porteiro", "seu.jose", headers_admin
    )

    mesmo_condominio = cadastrar(
        client, condominio["id"], "Outro José", "porteiro", "seu.jose", headers_admin
    )
    outro = cadastrar(
        client, outro_condominio["id"], "Outro José", "porteiro", "SEU.JOSE", headers_admin
    )

    assert mesmo_condominio.status_code == 409
    assert outro.status_code == 409


def test_rejeita_login_invalido(client, condominio, headers_admin):
    for login in ["jo", "seu jose", "josé", "a" * 51]:
        resposta = cadastrar(
            client, condominio["id"], "Seu José", "porteiro", login, headers_admin
        )

        assert resposta.status_code == 422


def test_rejeita_senha_curta(client, condominio, headers_admin):
    resposta = cadastrar(
        client,
        condominio["id"],
        "Seu José",
        "porteiro",
        "seu.jose",
        headers_admin,
        senha="1234567",
    )

    assert resposta.status_code == 422


def test_rejeita_papel_invalido(client, condominio, headers_admin):
    resposta = cadastrar(
        client, condominio["id"], "Fulano", "gerente", "fulano", headers_admin
    )

    assert resposta.status_code == 422


def test_nao_cria_administrador_pela_api(client, condominio, headers_admin):
    # Nem o próprio administrador cria outro pela API: eles nascem no terminal
    resposta = cadastrar(
        client, condominio["id"], "Intruso", "admin", "intruso", headers_admin
    )

    assert resposta.status_code == 422


def test_condominio_inexistente_devolve_404(client, headers_admin):
    resposta = cadastrar(client, 999, "Seu José", "porteiro", "seu.jose", headers_admin)

    assert resposta.status_code == 404


def test_lista_usuarios_em_ordem_alfabetica(client, condominio, headers_admin):
    cadastrar(client, condominio["id"], "Sandra", "sindico", "sandra", headers_admin)
    cadastrar(client, condominio["id"], "Antônio", "porteiro", "antonio", headers_admin)

    resposta = client.get(
        f"/condominios/{condominio['id']}/usuarios", headers=headers_admin
    )

    assert [u["nome"] for u in resposta.json()] == ["Antônio", "Sandra"]


def test_sindico_lista_usuarios_do_proprio_predio(
    client, condominio, headers_sindico
):
    resposta = client.get(
        f"/condominios/{condominio['id']}/usuarios", headers=headers_sindico
    )

    assert resposta.status_code == 200
    assert [u["login"] for u in resposta.json()] == ["sandra.sindica"]


def test_porteiro_nao_lista_usuarios(client, condominio, headers_porteiro):
    resposta = client.get(
        f"/condominios/{condominio['id']}/usuarios", headers=headers_porteiro
    )

    assert resposta.status_code == 403


def test_condominio_nao_enxerga_usuarios_de_outro(
    client, condominio, outro_condominio, headers_admin
):
    cadastrar(
        client, condominio["id"], "Seu José", "porteiro", "seu.jose", headers_admin
    )

    resposta = client.get(
        f"/condominios/{outro_condominio['id']}/usuarios", headers=headers_admin
    )

    assert resposta.json() == []


def test_sem_login_devolve_401(client, condominio):
    listar = client.get(f"/condominios/{condominio['id']}/usuarios")
    criar = client.post(
        f"/condominios/{condominio['id']}/usuarios",
        json={
            "nome": "Seu José",
            "papel": "porteiro",
            "login": "seu.jose",
            "senha": SENHA,
        },
    )

    assert listar.status_code == 401
    assert criar.status_code == 401


def definir_acesso(client, condominio_id, usuario_id, ativo, headers):
    """Atalho para ligar ou desligar o acesso de um usuário."""
    return client.patch(
        f"/condominios/{condominio_id}/usuarios/{usuario_id}",
        json={"ativo": ativo},
        headers=headers,
    )


def test_sindico_desativa_porteiro_e_ele_perde_o_acesso(
    client, condominio, headers_sindico
):
    porteiro = cadastrar(
        client, condominio["id"], "Seu José", "porteiro", "seu.jose", headers_sindico
    ).json()
    token = client.post(
        "/auth/login", data={"username": "seu.jose", "password": SENHA}
    ).json()["access_token"]
    headers_dele = {"Authorization": f"Bearer {token}"}
    assert client.get("/auth/eu", headers=headers_dele).status_code == 200

    resposta = definir_acesso(
        client, condominio["id"], porteiro["id"], False, headers_sindico
    )

    assert resposta.status_code == 200
    assert resposta.json()["ativo"] is False
    # O token que ele já tinha deixa de valer na chamada seguinte
    assert client.get("/auth/eu", headers=headers_dele).status_code == 401
    # E ele não consegue entrar de novo
    login = client.post("/auth/login", data={"username": "seu.jose", "password": SENHA})
    assert login.status_code == 401


def test_desativado_some_da_lista_padrao_e_fica_no_historico(
    client, condominio, headers_sindico
):
    porteiro = cadastrar(
        client, condominio["id"], "Seu José", "porteiro", "seu.jose", headers_sindico
    ).json()
    definir_acesso(client, condominio["id"], porteiro["id"], False, headers_sindico)

    url = f"/condominios/{condominio['id']}/usuarios"
    ativos = client.get(url, headers=headers_sindico).json()
    todos = client.get(url, params={"apenas_ativos": False}, headers=headers_sindico).json()

    assert [u["login"] for u in ativos] == ["sandra.sindica"]
    assert sorted(u["login"] for u in todos) == ["sandra.sindica", "seu.jose"]


def test_reativa_usuario(client, condominio, headers_sindico):
    porteiro = cadastrar(
        client, condominio["id"], "Seu José", "porteiro", "seu.jose", headers_sindico
    ).json()
    definir_acesso(client, condominio["id"], porteiro["id"], False, headers_sindico)

    resposta = definir_acesso(
        client, condominio["id"], porteiro["id"], True, headers_sindico
    )

    assert resposta.status_code == 200
    assert resposta.json()["ativo"] is True
    login = client.post("/auth/login", data={"username": "seu.jose", "password": SENHA})
    assert login.status_code == 200


def test_sindico_nao_altera_sindico(client, condominio, headers_admin, headers_sindico):
    outra = cadastrar(
        client, condominio["id"], "Outra", "sindico", "outra.sindica", headers_admin
    ).json()

    resposta = definir_acesso(
        client, condominio["id"], outra["id"], False, headers_sindico
    )

    assert resposta.status_code == 403


def test_ninguem_altera_o_proprio_acesso(client, condominio, headers_sindico):
    eu = client.get("/auth/eu", headers=headers_sindico).json()

    resposta = definir_acesso(client, condominio["id"], eu["id"], False, headers_sindico)

    assert resposta.status_code == 403


def test_porteiro_nao_altera_acesso(
    client, condominio, headers_admin, headers_porteiro
):
    outro = cadastrar(
        client, condominio["id"], "Outro", "porteiro", "outro.porteiro", headers_admin
    ).json()

    resposta = definir_acesso(
        client, condominio["id"], outro["id"], False, headers_porteiro
    )

    assert resposta.status_code == 403


def test_sindico_nao_altera_usuario_de_outro_predio(
    client, condominio, outro_condominio, headers_admin, headers_sindico
):
    alheio = cadastrar(
        client, outro_condominio["id"], "Seu Paulo", "porteiro", "seu.paulo", headers_admin
    ).json()

    pelo_proprio_predio = definir_acesso(
        client, condominio["id"], alheio["id"], False, headers_sindico
    )
    pelo_predio_alheio = definir_acesso(
        client, outro_condominio["id"], alheio["id"], False, headers_sindico
    )

    assert pelo_proprio_predio.status_code == 404
    assert pelo_predio_alheio.status_code == 404


def test_admin_desativa_sindico(client, condominio, headers_admin):
    sindica = cadastrar(
        client, condominio["id"], "Sandra", "sindico", "sandra", headers_admin
    ).json()

    resposta = definir_acesso(
        client, condominio["id"], sindica["id"], False, headers_admin
    )

    assert resposta.status_code == 200


def test_usuario_inexistente_devolve_404(client, condominio, headers_admin):
    resposta = definir_acesso(client, condominio["id"], 999, False, headers_admin)

    assert resposta.status_code == 404