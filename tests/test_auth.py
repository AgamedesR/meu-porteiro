"""Testes do login."""
import jwt
import pytest

from app.config import settings

SENHA = "senha-de-teste-123"


@pytest.fixture()
def usuario(client, condominio):
    """O porteiro Seu José, com login seu.jose."""
    return client.post(
        f"/condominios/{condominio['id']}/usuarios",
        json={
            "nome": "Seu José",
            "papel": "porteiro",
            "login": "seu.jose",
            "senha": SENHA,
        },
    ).json()


def entrar(client, login, senha):
    """Atalho para o login. O formulário vai como data, e não como JSON."""
    return client.post("/auth/login", data={"username": login, "password": senha})


def test_login_devolve_token_do_usuario(client, usuario):
    resposta = entrar(client, "seu.jose", SENHA)

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["token_type"] == "bearer"
    dados = jwt.decode(
        corpo["access_token"], settings.secret_key, algorithms=["HS256"]
    )
    assert dados["sub"] == str(usuario["id"])


def test_login_ignora_maiusculas_e_espacos(client, usuario):
    resposta = entrar(client, "  SEU.Jose ", SENHA)

    assert resposta.status_code == 200


def test_senha_errada_devolve_401(client, usuario):
    resposta = entrar(client, "seu.jose", "senha-errada-123")

    assert resposta.status_code == 401
    assert resposta.json()["detail"] == "Login ou senha incorretos"
    assert resposta.headers["www-authenticate"] == "Bearer"


def test_login_inexistente_responde_igual_a_senha_errada(client, usuario):
    senha_errada = entrar(client, "seu.jose", "senha-errada-123")
    sem_login = entrar(client, "ninguem", SENHA)

    assert sem_login.status_code == 401
    assert sem_login.json() == senha_errada.json()


def test_login_exige_formulario_e_nao_json(client, usuario):
    resposta = client.post(
        "/auth/login", json={"username": "seu.jose", "password": SENHA}
    )

    assert resposta.status_code == 422