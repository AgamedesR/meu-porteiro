"""Testes do reenvio do aviso aos moradores."""
from datetime import timedelta

import pytest
from sqlalchemy import update

from app.models.notificacao import Notificacao
from app.tempo import agora_utc

TEL_ANA = "5583988880000"
TEL_MARIA = "5583999990000"


def cadastrar_morador(client, condominio_id, unidade_id, nome, telefone, headers):
    """Atalho para cadastrar um morador nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/moradores",
        json={"unidade_id": unidade_id, "nome": nome, "telefone": telefone},
        headers=headers,
    ).json()


def registrar(client, condominio_id, headers, **campos):
    """Atalho para registrar uma encomenda nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/encomendas", json=campos, headers=headers
    )


def reenviar(client, condominio_id, encomenda_id, headers, **parametros):
    """Atalho para pedir o reenvio do aviso de uma encomenda."""
    return client.post(
        f"/condominios/{condominio_id}/encomendas/{encomenda_id}/avisos",
        params=parametros,
        headers=headers,
    )


def envelhecer_os_avisos(fabrica_de_sessoes, minutos=10):
    """Recua o horário dos avisos enviados, como se tivessem saído há minutos."""
    with fabrica_de_sessoes() as db:
        db.execute(
            update(Notificacao)
            .where(Notificacao.status == "enviada")
            .values(enviada_em=agora_utc() - timedelta(minutes=minutos))
        )
        db.commit()


@pytest.fixture()
def moradores(client, condominio, unidade, headers_admin):
    """A Ana e a Maria, moradoras da unidade 901."""
    cadastrar_morador(
        client, condominio["id"], unidade["id"], "Ana", "83988880000", headers_admin
    )
    cadastrar_morador(
        client, condominio["id"], unidade["id"], "Maria", "83999990000", headers_admin
    )


def test_tentar_de_novo_avisa_so_quem_falhou(
    client, condominio, unidade, moradores, headers_porteiro, enviador
):
    enviador.falhar_para = {TEL_ANA}
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()
    enviador.falhar_para = set()

    resposta = reenviar(client, condominio["id"], encomenda["id"], headers_porteiro)

    # Logo depois do registro, sem esperar: quem nunca recebeu pode ser avisado já
    assert resposta.status_code == 200
    assert resposta.json()["avisos"] == [{"morador": "Ana", "status": "enviada"}]
    # A Maria não recebeu uma segunda mensagem
    assert [telefone for telefone, _ in enviador.enviadas] == [TEL_MARIA, TEL_ANA]


def test_depois_de_falha_total_o_reenvio_marca_a_encomenda_como_avisada(
    client, condominio, unidade, moradores, headers_porteiro, enviador
):
    enviador.falhar_para = {TEL_ANA, TEL_MARIA}
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()
    assert encomenda["status"] == "recebida"
    enviador.falhar_para = set()

    resposta = reenviar(client, condominio["id"], encomenda["id"], headers_porteiro)

    corpo = resposta.json()
    assert [a["status"] for a in corpo["avisos"]] == ["enviada", "enviada"]
    assert corpo["status"] == "avisada"
    lista = client.get(
        f"/condominios/{condominio['id']}/encomendas", headers=headers_porteiro
    ).json()
    assert [(e["status"], e["avisada_em"] is not None) for e in lista] == [
        ("avisada", True)
    ]


def test_reenviar_para_todos_exige_intervalo_minimo(
    client, condominio, unidade, moradores, headers_porteiro, enviador
):
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()

    resposta = reenviar(
        client, condominio["id"], encomenda["id"], headers_porteiro, apenas_quem_falta=False
    )

    assert resposta.status_code == 429
    assert int(resposta.headers["retry-after"]) > 0
    assert "aguarde" in resposta.json()["detail"].lower()
    # Nada foi enviado além dos dois avisos do registro
    assert len(enviador.enviadas) == 2


def test_reenviar_para_todos_depois_do_intervalo(
    client, condominio, unidade, moradores, headers_porteiro, enviador, fabrica_de_sessoes
):
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()
    envelhecer_os_avisos(fabrica_de_sessoes)

    resposta = reenviar(
        client, condominio["id"], encomenda["id"], headers_porteiro, apenas_quem_falta=False
    )

    assert resposta.status_code == 200
    assert [a["status"] for a in resposta.json()["avisos"]] == ["enviada", "enviada"]
    assert len(enviador.enviadas) == 4


def test_sem_ninguem_a_avisar_devolve_409(
    client, condominio, unidade, moradores, headers_porteiro, enviador
):
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()

    # Todos já receberam, então "tentar de novo" não tem a quem enviar
    resposta = reenviar(client, condominio["id"], encomenda["id"], headers_porteiro)

    assert resposta.status_code == 409
    assert len(enviador.enviadas) == 2


def test_cada_morador_recebe_no_maximo_5_avisos_por_encomenda(
    client, condominio, unidade, moradores, headers_porteiro, enviador, fabrica_de_sessoes
):
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()  # 1 aviso para cada morador

    for _ in range(4):  # mais 4: 5 para cada morador
        envelhecer_os_avisos(fabrica_de_sessoes)
        resposta = reenviar(
            client, condominio["id"], encomenda["id"], headers_porteiro, apenas_quem_falta=False
        )
        assert resposta.status_code == 200

    envelhecer_os_avisos(fabrica_de_sessoes)
    resposta = reenviar(
        client, condominio["id"], encomenda["id"], headers_porteiro, apenas_quem_falta=False
    )

    assert resposta.status_code == 409
    assert len(enviador.enviadas) == 10


def test_encomenda_retirada_nao_recebe_reenvio(
    client, condominio, unidade, moradores, headers_porteiro, codigo_da_encomenda
):
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()
    codigo = codigo_da_encomenda(encomenda["id"])
    client.post(
        f"/condominios/{condominio['id']}/encomendas/codigo/{codigo}/retirada",
        json={"retirado_por_nome": "Vizinho"},
        headers=headers_porteiro,
    )

    resposta = reenviar(client, condominio["id"], encomenda["id"], headers_porteiro)

    assert resposta.status_code == 409


def test_so_o_porteiro_reenvia(
    client,
    condominio,
    unidade,
    moradores,
    headers_porteiro,
    headers_sindico,
    headers_admin,
):
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()

    sem_login = client.post(
        f"/condominios/{condominio['id']}/encomendas/{encomenda['id']}/avisos"
    )

    assert sem_login.status_code == 401
    assert reenviar(client, condominio["id"], encomenda["id"], headers_sindico).status_code == 403
    assert reenviar(client, condominio["id"], encomenda["id"], headers_admin).status_code == 403


def test_reenvio_de_encomenda_alheia_ou_inexistente_devolve_404(
    client,
    condominio,
    unidade,
    moradores,
    outro_condominio,
    headers_porteiro,
    novo_usuario,
):
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()
    porteiro_do_outro = novo_usuario(
        outro_condominio["id"], "porteiro", "porteiro.do.outro"
    )

    inexistente = reenviar(client, condominio["id"], 999, headers_porteiro)
    # Encomenda do prédio 1 pedida pelo porteiro do prédio 2, no prédio dele
    alheia = reenviar(client, outro_condominio["id"], encomenda["id"], porteiro_do_outro)
    # Porteiro do prédio 1 tentando atuar no prédio 2
    outro_predio = reenviar(client, outro_condominio["id"], encomenda["id"], headers_porteiro)

    assert inexistente.status_code == alheia.status_code == outro_predio.status_code == 404


def test_resposta_do_reenvio_nao_expoe_telefone_nem_codigo(
    client, condominio, unidade, moradores, headers_porteiro, enviador
):
    enviador.falhar_para = {TEL_ANA}
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()
    enviador.falhar_para = set()

    corpo = reenviar(client, condominio["id"], encomenda["id"], headers_porteiro).json()

    assert set(corpo) == {"status", "avisos"}
    assert all(set(aviso) == {"morador", "status"} for aviso in corpo["avisos"])


def test_erro_inesperado_no_reenvio_mostra_o_que_ficou_pendente(
    client, condominio, unidade, moradores, headers_porteiro, enviador, fabrica_de_sessoes
):
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()
    envelhecer_os_avisos(fabrica_de_sessoes)
    enviador.quebrar = True

    resposta = reenviar(
        client, condominio["id"], encomenda["id"], headers_porteiro, apenas_quem_falta=False
    )

    # O erro vai para o log, e a resposta mostra o que ficou pendente
    assert resposta.status_code == 200
    assert resposta.json()["avisos"] == [{"morador": "Ana", "status": "pendente"}]