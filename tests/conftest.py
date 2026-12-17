"""Preparações compartilhadas pelos testes.

Cada teste recebe uma API ligada a um banco SQLite em memória, criado do
zero e descartado no fim, e a um canal de WhatsApp de mentira.
"""
import os

# Precisa vir antes de importar a aplicação: o Settings exige a chave secreta.
# Uma variável de ambiente tem prioridade sobre o .env, então os testes
# nunca usam a chave real
os.environ.setdefault(
    "SECRET_KEY", "chave-so-para-testes-0123456789-abcdefghij-xyz"
)
os.environ.setdefault("SIMULADOR_ATIVO", "true")

os.environ.setdefault("WHATSAPP_GATEWAY_URL", "")
os.environ.setdefault("WHATSAPP_GATEWAY_TOKEN", "")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (registra os modelos no Base)
from app.db import Base, get_db
from app.main import app
from app.models.usuario import Usuario
from app.models.encomenda import Encomenda
from app.schemas.usuario import AdminCriar, UsuarioCriar
from app.services import usuario as service_usuario
from app.whatsapp import FalhaNoEnvio, obter_enviador

SENHA_DE_TESTE = "senha-de-teste-123"


class EnviadorDeTeste:
    """Canal de WhatsApp de mentira: guarda o que recebeu e pode falhar.

    - falhar_para: telefones para os quais o envio falha (FalhaNoEnvio)
    - quebrar: faz qualquer envio levantar um erro inesperado
    """

    canal = "teste"

    def __init__(self):
        self.enviadas = []
        self.falhar_para = set()
        self.quebrar = False

    def enviar(self, telefone, texto):
        if self.quebrar:
            raise RuntimeError("o servidor do WhatsApp caiu")
        if telefone in self.falhar_para:
            raise FalhaNoEnvio("número inválido")
        self.enviadas.append((telefone, texto))


def entrar(client, login):
    """Faz o login pela API e devolve o cabeçalho de autorização."""
    resposta = client.post(
        "/auth/login", data={"username": login, "password": SENHA_DE_TESTE}
    )
    return {"Authorization": f"Bearer {resposta.json()['access_token']}"}


@pytest.fixture()
def fabrica_de_sessoes():
    """Banco novo em memória; devolve a fábrica de sessões ligada a ele."""
    # StaticPool mantém uma única conexão, senão cada thread veria um
    # banco em memória diferente (e vazio)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False)
    engine.dispose()


@pytest.fixture()
def enviador():
    """O canal de envio de mentira usado pela API durante o teste."""
    return EnviadorDeTeste()


@pytest.fixture()
def client(fabrica_de_sessoes, enviador):
    """Cliente HTTP de teste, ligado ao banco novo e ao canal de mentira."""

    def get_db_de_teste():
        db = fabrica_de_sessoes()
        try:
            yield db
        finally:
            db.close()

    # Troca o banco e o canal de envio reais pelos de teste, só durante o teste
    app.dependency_overrides[get_db] = get_db_de_teste
    app.dependency_overrides[obter_enviador] = lambda: enviador
    with TestClient(app) as cliente:
        yield cliente
    app.dependency_overrides.clear()


@pytest.fixture()
def admin(fabrica_de_sessoes):
    """Um administrador, criado direto no banco (como o comando do terminal)."""
    with fabrica_de_sessoes() as db:
        usuario = service_usuario.criar_admin(
            db,
            AdminCriar(nome="Admin", login="admin.teste", senha=SENHA_DE_TESTE),
        )
        return {"id": usuario.id, "login": usuario.login}


@pytest.fixture()
def headers_admin(client, admin):
    """Cabeçalho de autorização do administrador."""
    return entrar(client, admin["login"])


@pytest.fixture()
def novo_usuario(client, fabrica_de_sessoes, admin):
    """Fábrica: cria um usuário direto no banco e devolve o cabeçalho de login.

    Uso: headers = novo_usuario(condominio["id"], "porteiro", "um.login")
    """

    def criar(condominio_id, papel, login):
        with fabrica_de_sessoes() as db:
            criador = db.get(Usuario, admin["id"])
            service_usuario.criar_usuario(
                db,
                condominio_id,
                UsuarioCriar(
                    nome=login, papel=papel, login=login, senha=SENHA_DE_TESTE
                ),
                criador,
            )
        return entrar(client, login)

    return criar


@pytest.fixture()
def condominio(client, headers_admin):
    """Um condomínio já cadastrado."""
    return client.post(
        "/condominios", json={"nome": "Edifício Aurora"}, headers=headers_admin
    ).json()


@pytest.fixture()
def outro_condominio(client, headers_admin):
    """Um segundo condomínio, para testar o isolamento entre prédios."""
    return client.post(
        "/condominios", json={"nome": "Residencial Sol"}, headers=headers_admin
    ).json()


@pytest.fixture()
def headers_sindico(condominio, novo_usuario):
    """Cabeçalho de autorização da síndica do primeiro condomínio."""
    return novo_usuario(condominio["id"], "sindico", "sandra.sindica")


@pytest.fixture()
def headers_porteiro(condominio, novo_usuario):
    """Cabeçalho de autorização do porteiro do primeiro condomínio."""
    return novo_usuario(condominio["id"], "porteiro", "porteiro.teste")


@pytest.fixture()
def porteiro(client, headers_porteiro):
    """Os dados do porteiro do primeiro condomínio (quem está logado)."""
    return client.get("/auth/eu", headers=headers_porteiro).json()


@pytest.fixture()
def codigo_da_encomenda(fabrica_de_sessoes):
    """Lê o código de retirada direto do banco.

    A API não devolve mais o código (só o morador o conhece, por mensagem),
    então o teste o lê por dentro para fazer o papel do morador.
    """

    def ler(encomenda_id):
        with fabrica_de_sessoes() as db:
            return db.get(Encomenda, encomenda_id).codigo_retirada

    return ler


@pytest.fixture()
def unidade(client, condominio, headers_admin):
    """A unidade 901, cadastrada no primeiro condomínio."""
    resposta = client.post(
        f"/condominios/{condominio['id']}/unidades",
        json={"andar": 9, "numero": "901"},
        headers=headers_admin,
    )
    return resposta.json()


@pytest.fixture()
def unidade_do_outro(client, outro_condominio, headers_admin):
    """A unidade 901, cadastrada no segundo condomínio."""
    resposta = client.post(
        f"/condominios/{outro_condominio['id']}/unidades",
        json={"andar": 9, "numero": "901"},
        headers=headers_admin,
    )
    return resposta.json()