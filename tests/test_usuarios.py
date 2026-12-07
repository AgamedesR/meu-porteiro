"""Testes das rotas de usuário."""

SENHA = "senha-de-teste-123"


def cadastrar(client, condominio_id, nome, papel, login, senha=SENHA):
    """Atalho para cadastrar um usuário nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/usuarios",
        json={"nome": nome, "papel": papel, "login": login, "senha": senha},
    )


def test_cria_porteiro(client, condominio):
    resposta = cadastrar(client, condominio["id"], "Seu José", "porteiro", "seu.jose")

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["papel"] == "porteiro"
    assert corpo["login"] == "seu.jose"
    assert corpo["condominio_id"] == condominio["id"]
    assert corpo["ativo"] is True


def test_resposta_nao_expoe_a_senha(client, condominio):
    corpo = cadastrar(
        client, condominio["id"], "Seu José", "porteiro", "seu.jose"
    ).json()

    assert "senha" not in corpo
    assert "senha_hash" not in corpo


def test_normaliza_o_login(client, condominio):
    resposta = cadastrar(
        client, condominio["id"], "Seu José", "porteiro", "  Seu.Jose "
    )

    assert resposta.status_code == 201
    assert resposta.json()["login"] == "seu.jose"


def test_rejeita_login_repetido_ate_em_outro_condominio(
    client, condominio, outro_condominio
):
    cadastrar(client, condominio["id"], "Seu José", "porteiro", "seu.jose")

    mesmo_condominio = cadastrar(
        client, condominio["id"], "Outro José", "porteiro", "seu.jose"
    )
    outro = cadastrar(
        client, outro_condominio["id"], "Outro José", "porteiro", "SEU.JOSE"
    )

    assert mesmo_condominio.status_code == 409
    assert outro.status_code == 409


def test_rejeita_login_invalido(client, condominio):
    for login in ["jo", "seu jose", "josé", "a" * 51]:
        resposta = cadastrar(client, condominio["id"], "Seu José", "porteiro", login)

        assert resposta.status_code == 422


def test_rejeita_senha_curta(client, condominio):
    resposta = cadastrar(
        client, condominio["id"], "Seu José", "porteiro", "seu.jose", senha="1234567"
    )

    assert resposta.status_code == 422


def test_rejeita_papel_invalido(client, condominio):
    resposta = cadastrar(client, condominio["id"], "Fulano", "administrador", "fulano")

    assert resposta.status_code == 422


def test_condominio_inexistente_devolve_404(client):
    resposta = cadastrar(client, 999, "Seu José", "porteiro", "seu.jose")

    assert resposta.status_code == 404


def test_lista_usuarios_em_ordem_alfabetica(client, condominio):
    cadastrar(client, condominio["id"], "Sandra", "sindico", "sandra")
    cadastrar(client, condominio["id"], "Antônio", "porteiro", "antonio")

    resposta = client.get(f"/condominios/{condominio['id']}/usuarios")

    nomes = [u["nome"] for u in resposta.json()]
    assert nomes == ["Antônio", "Sandra"]


def test_condominio_nao_enxerga_usuarios_de_outro(
    client, condominio, outro_condominio
):
    cadastrar(client, condominio["id"], "Seu José", "porteiro", "seu.jose")

    resposta = client.get(f"/condominios/{outro_condominio['id']}/usuarios")

    assert resposta.json() == []


def test_nao_cria_administrador_pela_api(client, condominio):
    # O papel admin não existe para o cadastro pela API: ninguém se promove
    resposta = cadastrar(client, condominio["id"], "Intruso", "admin", "intruso")

    assert resposta.status_code == 422