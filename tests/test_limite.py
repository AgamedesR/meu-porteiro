"""Testes do limite de tentativas erradas (login e código de retirada)."""
from datetime import timedelta

from app.models.tentativa import Tentativa
from app.services.limite import agora_utc

SENHA = "senha-de-teste-123"
SENHA_ERRADA = "senha-errada-123"


def tentar_login(client, login, senha):
    """Atalho para o login, que vai como formulário."""
    return client.post("/auth/login", data={"username": login, "password": senha})


def conferir(client, condominio_id, codigo, headers):
    """Atalho para conferir a encomenda de um código."""
    return client.get(
        f"/condominios/{condominio_id}/encomendas/codigo/{codigo}", headers=headers
    )


def retirar(client, condominio_id, codigo, headers):
    """Atalho para confirmar a retirada de um código."""
    return client.post(
        f"/condominios/{condominio_id}/encomendas/codigo/{codigo}/retirada",
        json={"retirado_por_nome": "Vizinho"},
        headers=headers,
    )


def registrar_e_separar_um_codigo_errado(client, condominio, unidade, headers):
    """Registra uma encomenda e devolve (código certo, um código que não existe)."""
    encomenda = client.post(
        f"/condominios/{condominio['id']}/encomendas",
        json={"unidade_id": unidade["id"]},
        headers=headers,
    ).json()
    certo = encomenda["codigo_retirada"]
    errado = "0000" if certo != "0000" else "0001"
    return certo, errado


def test_bloqueia_o_login_depois_de_5_senhas_erradas(
    client, condominio, novo_usuario
):
    novo_usuario(condominio["id"], "porteiro", "seu.jose")

    for _ in range(5):
        assert tentar_login(client, "seu.jose", SENHA_ERRADA).status_code == 401

    # Até a senha certa fica bloqueada, e a resposta diz quanto esperar
    resposta = tentar_login(client, "seu.jose", SENHA)
    assert resposta.status_code == 429
    assert int(resposta.headers["retry-after"]) > 0


def test_bloqueio_vale_so_para_o_login_que_errou(client, condominio, novo_usuario):
    novo_usuario(condominio["id"], "porteiro", "seu.jose")
    novo_usuario(condominio["id"], "porteiro", "outro.porteiro")

    for _ in range(5):
        tentar_login(client, "seu.jose", SENHA_ERRADA)

    assert tentar_login(client, "outro.porteiro", SENHA).status_code == 200


def test_login_inexistente_tambem_e_limitado(client):
    # Se só os logins reais fossem bloqueados, o bloqueio revelaria quais existem
    for _ in range(5):
        assert tentar_login(client, "ninguem", SENHA).status_code == 401

    assert tentar_login(client, "ninguem", SENHA).status_code == 429


def test_login_certo_zera_as_falhas(client, condominio, novo_usuario):
    novo_usuario(condominio["id"], "porteiro", "seu.jose")

    for _ in range(4):
        tentar_login(client, "seu.jose", SENHA_ERRADA)
    assert tentar_login(client, "seu.jose", SENHA).status_code == 200

    # Mais 4 erros: sem o zeramento, já seriam 8 e o login estaria bloqueado
    for _ in range(4):
        assert tentar_login(client, "seu.jose", SENHA_ERRADA).status_code == 401
    assert tentar_login(client, "seu.jose", SENHA).status_code == 200


def test_falhas_antigas_nao_bloqueiam(
    client, condominio, novo_usuario, fabrica_de_sessoes
):
    novo_usuario(condominio["id"], "porteiro", "seu.jose")
    antigo = agora_utc() - timedelta(minutes=30)
    with fabrica_de_sessoes() as db:
        db.add_all(
            [Tentativa(tipo="login", chave="seu.jose", momento=antigo) for _ in range(5)]
        )
        db.commit()

    # A janela é de 15 minutos: falhas de 30 minutos atrás não contam
    assert tentar_login(client, "seu.jose", SENHA).status_code == 200


def test_bloqueia_o_porteiro_depois_de_5_codigos_errados(
    client, condominio, unidade, headers_porteiro
):
    certo, errado = registrar_e_separar_um_codigo_errado(
        client, condominio, unidade, headers_porteiro
    )

    for _ in range(5):
        assert conferir(client, condominio["id"], errado, headers_porteiro).status_code == 404

    # Até o código certo fica bloqueado
    resposta = conferir(client, condominio["id"], certo, headers_porteiro)
    assert resposta.status_code == 429
    assert int(resposta.headers["retry-after"]) > 0


def test_conferir_e_retirar_contam_juntos(
    client, condominio, unidade, headers_porteiro
):
    certo, errado = registrar_e_separar_um_codigo_errado(
        client, condominio, unidade, headers_porteiro
    )

    for _ in range(3):
        conferir(client, condominio["id"], errado, headers_porteiro)
    for _ in range(2):
        retirar(client, condominio["id"], errado, headers_porteiro)

    resposta = conferir(client, condominio["id"], certo, headers_porteiro)
    assert resposta.status_code == 429


def test_bloqueio_do_codigo_vale_so_para_o_porteiro_que_errou(
    client, condominio, unidade, headers_porteiro, novo_usuario
):
    outro = novo_usuario(condominio["id"], "porteiro", "outro.porteiro")
    certo, errado = registrar_e_separar_um_codigo_errado(
        client, condominio, unidade, headers_porteiro
    )

    for _ in range(5):
        conferir(client, condominio["id"], errado, headers_porteiro)

    assert conferir(client, condominio["id"], certo, outro).status_code == 200


def test_codigo_certo_nao_zera_as_falhas(
    client, condominio, unidade, headers_porteiro
):
    certo, errado = registrar_e_separar_um_codigo_errado(
        client, condominio, unidade, headers_porteiro
    )

    for _ in range(4):
        conferir(client, condominio["id"], errado, headers_porteiro)
    # Um código certo no meio não pode zerar o contador
    assert conferir(client, condominio["id"], certo, headers_porteiro).status_code == 200
    assert conferir(client, condominio["id"], errado, headers_porteiro).status_code == 404

    assert conferir(client, condominio["id"], certo, headers_porteiro).status_code == 429