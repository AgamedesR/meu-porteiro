"""Testes das rotas de condomínio, que só o administrador acessa."""


def test_cria_condominio_com_modo_de_aviso_padrao(client, headers_admin):
    resposta = client.post(
        "/condominios", json={"nome": "Edifício Aurora"}, headers=headers_admin
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["id"] == 1
    assert corpo["nome"] == "Edifício Aurora"
    assert corpo["modo_aviso"] == "todos"


def test_rejeita_nome_vazio(client, headers_admin):
    resposta = client.post("/condominios", json={"nome": ""}, headers=headers_admin)

    assert resposta.status_code == 422


def test_rejeita_modo_de_aviso_invalido(client, headers_admin):
    resposta = client.post(
        "/condominios",
        json={"nome": "Aurora", "modo_aviso": "qualquer"},
        headers=headers_admin,
    )

    assert resposta.status_code == 422


def test_lista_condominios_em_ordem_alfabetica(client, headers_admin):
    client.post("/condominios", json={"nome": "Residencial Sol"}, headers=headers_admin)
    client.post("/condominios", json={"nome": "Edifício Aurora"}, headers=headers_admin)

    resposta = client.get("/condominios", headers=headers_admin)

    assert resposta.status_code == 200
    nomes = [c["nome"] for c in resposta.json()]
    assert nomes == ["Edifício Aurora", "Residencial Sol"]


def test_sem_login_devolve_401(client):
    criar = client.post("/condominios", json={"nome": "Aurora"})
    listar = client.get("/condominios")

    assert criar.status_code == 401
    assert listar.status_code == 401


def test_sindico_nao_acessa_os_condominios(client, headers_sindico):
    criar = client.post(
        "/condominios", json={"nome": "Outro"}, headers=headers_sindico
    )
    listar = client.get("/condominios", headers=headers_sindico)

    assert criar.status_code == 403
    assert listar.status_code == 403