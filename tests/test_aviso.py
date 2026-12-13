"""Testes do aviso aos moradores (com um canal de envio de mentira)."""
import logging

import pytest
from sqlalchemy import select

from app.models.condominio import Condominio
from app.models.encomenda import Encomenda
from app.models.morador import Morador
from app.models.notificacao import Notificacao
from app.models.unidade import Unidade
from app.services.aviso import avisar_moradores, telefone_internacional
from app.whatsapp import EnviadorSimulado, FalhaNoEnvio

TEL_ANA = "5583988880000"
TEL_MARIA = "5583999990000"


class EnviadorDeTeste:
    """Guarda o que recebeu e pode falhar para telefones escolhidos."""

    canal = "teste"

    def __init__(self, falhar_para=()):
        self.enviadas = []
        self.falhar_para = set(falhar_para)

    def enviar(self, telefone, texto):
        if telefone in self.falhar_para:
            raise FalhaNoEnvio("número inválido")
        self.enviadas.append((telefone, texto))


class EnviadorQuebrado:
    """Simula um erro inesperado (um bug), e não uma falha de envio."""

    canal = "teste"

    def enviar(self, telefone, texto):
        raise RuntimeError("o servidor do WhatsApp caiu")


@pytest.fixture()
def db(fabrica_de_sessoes):
    with fabrica_de_sessoes() as sessao:
        yield sessao


def montar_cenario(
    db,
    moradores=(("Maria", "83999990000"), ("Ana", "83988880000")),
    modo_aviso="todos",
    destinatario="Maria",
    destinatario_nome=None,
    transportadora="Mercado Livre",
):
    """Cria um condomínio, a unidade 901, os moradores e uma encomenda."""
    condominio = Condominio(nome="Edifício Aurora", modo_aviso=modo_aviso)
    unidade = Unidade(condominio=condominio, andar=9, numero="901")
    lista = [Morador(unidade=unidade, nome=n, telefone=t) for n, t in moradores]
    db.add_all([condominio, unidade, *lista])
    db.flush()
    escolhido = next((m for m in lista if m.nome == destinatario), None)
    encomenda = Encomenda(
        condominio_id=condominio.id,
        unidade_id=unidade.id,
        destinatario_id=escolhido.id if escolhido else None,
        destinatario_nome=destinatario_nome,
        transportadora=transportadora,
        codigo_retirada="4363",
    )
    db.add(encomenda)
    db.commit()
    return encomenda, lista


@pytest.mark.parametrize(
    "entrada, esperado",
    [
        ("83999990000", "5583999990000"),
        ("8333334444", "558333334444"),
        ("5583999990000", "5583999990000"),
        ("558333334444", "558333334444"),
    ],
)
def test_telefone_vira_formato_internacional(entrada, esperado):
    assert telefone_internacional(entrada) == esperado


def test_avisa_todos_os_moradores_da_unidade(db):
    encomenda, _ = montar_cenario(db)
    enviador = EnviadorDeTeste()

    notificacoes = avisar_moradores(db, encomenda, enviador)

    # Em ordem alfabética: Ana e depois Maria
    assert [t for t, _ in enviador.enviadas] == [TEL_ANA, TEL_MARIA]
    assert [n.status for n in notificacoes] == ["enviada", "enviada"]
    texto = enviador.enviadas[0][1]
    assert "*Maria*" in texto and "apto 901" in texto
    assert "Edifício Aurora" in texto and "Mercado Livre" in texto
    assert "*4363*" in texto
    assert "Qualquer morador" in texto


def test_marca_a_encomenda_como_avisada(db):
    encomenda, _ = montar_cenario(db)

    avisar_moradores(db, encomenda, EnviadorDeTeste())

    assert encomenda.status == "avisada"
    assert encomenda.avisada_em is not None


def test_uma_falha_nao_impede_os_outros(db):
    encomenda, _ = montar_cenario(db)
    enviador = EnviadorDeTeste(falhar_para={TEL_ANA})

    notificacoes = avisar_moradores(db, encomenda, enviador)

    # Ana vem primeiro e falha; a Maria é avisada mesmo assim
    assert [n.status for n in notificacoes] == ["falhou", "enviada"]
    assert notificacoes[0].erro == "número inválido"
    assert [t for t, _ in enviador.enviadas] == [TEL_MARIA]
    assert encomenda.status == "avisada"


def test_se_todos_falham_a_encomenda_continua_recebida(db):
    encomenda, _ = montar_cenario(db)
    enviador = EnviadorDeTeste(falhar_para={TEL_ANA, TEL_MARIA})

    notificacoes = avisar_moradores(db, encomenda, enviador)

    assert [n.status for n in notificacoes] == ["falhou", "falhou"]
    assert encomenda.status == "recebida"
    assert encomenda.avisada_em is None


def test_modo_destinatario_primeiro_avisa_so_o_destinatario(db):
    encomenda, _ = montar_cenario(db, modo_aviso="destinatario_primeiro")
    enviador = EnviadorDeTeste()

    avisar_moradores(db, encomenda, enviador)

    assert [t for t, _ in enviador.enviadas] == [TEL_MARIA]
    assert "Qualquer morador" not in enviador.enviadas[0][1]


def test_modo_discreto_sem_destinatario_avisa_todos(db):
    encomenda, _ = montar_cenario(
        db, modo_aviso="destinatario_primeiro", destinatario=None
    )
    enviador = EnviadorDeTeste()

    avisar_moradores(db, encomenda, enviador)

    assert len(enviador.enviadas) == 2


def test_mensagem_usa_o_nome_da_etiqueta(db):
    encomenda, _ = montar_cenario(db, destinatario=None, destinatario_nome="Joana")
    enviador = EnviadorDeTeste()

    avisar_moradores(db, encomenda, enviador)

    assert "*Joana* (apto 901)" in enviador.enviadas[0][1]


def test_mensagem_sem_nome_cita_o_apartamento(db):
    encomenda, _ = montar_cenario(db, destinatario=None)
    enviador = EnviadorDeTeste()

    avisar_moradores(db, encomenda, enviador)

    assert "para o *apto 901*" in enviador.enviadas[0][1]


def test_moradores_inativos_nao_sao_avisados(db):
    encomenda, moradores = montar_cenario(db)
    moradores[1].ativo = False  # a Ana se mudou
    db.commit()
    enviador = EnviadorDeTeste()

    avisar_moradores(db, encomenda, enviador)

    assert [t for t, _ in enviador.enviadas] == [TEL_MARIA]


def test_unidade_sem_moradores_nao_gera_aviso(db):
    encomenda, _ = montar_cenario(db, moradores=(), destinatario=None)

    notificacoes = avisar_moradores(db, encomenda, EnviadorDeTeste())

    assert notificacoes == []
    assert encomenda.status == "recebida"


def test_erro_inesperado_deixa_a_notificacao_pendente(db):
    encomenda, _ = montar_cenario(db)

    with pytest.raises(RuntimeError):
        avisar_moradores(db, encomenda, EnviadorQuebrado())

    # A tentativa foi gravada antes do envio, então não se perdeu
    notificacoes = list(db.scalars(select(Notificacao)))
    assert [n.status for n in notificacoes] == ["pendente"]
    assert encomenda.status == "recebida"


def test_enviador_simulado_so_registra_no_log(caplog):
    with caplog.at_level(logging.INFO, logger="meu_porteiro.whatsapp"):
        EnviadorSimulado().enviar(TEL_MARIA, "olá")

    assert TEL_MARIA in caplog.text
    assert "olá" in caplog.text