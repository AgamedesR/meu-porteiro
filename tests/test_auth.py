"""Testes do login."""
import jwt
import pytest

from app.config import settings
from app.seguranca import criar_token_de_acesso

SENHA = "senha-de-teste-123"


@pytest.fixture()
def usuario(client, condominio, headers_admin):
    """O porteiro Seu José, com login seu.jose, cadastrado pelo administrador."""
    resposta = client.post(
        f"/condominios/{condominio['id']}/usuarios",
        json={
            "nome": "Seu José",
            "papel": "porteiro",
            "login": "seu.jose",
            "senha": SENHA,
        },
        headers=headers_admin,
    )
    # Se o cadastro falhar, o erro aparece aqui, e não três testes depois
    assert resposta.status_code == 201
    return resposta.json()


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


def test_eu_devolve_o_usuario_dono_do_token(client, usuario):
    token = entrar(client, "seu.jose", SENHA).json()["access_token"]

    resposta = client.get("/auth/eu", headers={"Authorization": f"Bearer {token}"})

    assert resposta.status_code == 200
    assert resposta.json()["id"] == usuario["id"]
    assert resposta.json()["login"] == "seu.jose"


def test_eu_sem_token_devolve_401(client):
    resposta = client.get("/auth/eu")

    assert resposta.status_code == 401
    assert resposta.json()["detail"] == "Credenciais inválidas"
    assert resposta.headers["www-authenticate"] == "Bearer"


def test_eu_com_token_invalido_devolve_401(client):
    resposta = client.get(
        "/auth/eu", headers={"Authorization": "Bearer isto.nao.e-um-token"}
    )

    assert resposta.status_code == 401


def test_eu_com_token_de_usuario_inexistente_devolve_401(client):
    # Um token perfeitamente assinado, mas de um id que não existe no banco
    token = criar_token_de_acesso(999)

    resposta = client.get("/auth/eu", headers={"Authorization": f"Bearer {token}"})

    assert resposta.status_code == 401