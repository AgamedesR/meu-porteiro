"""Testes dos horários: tudo é gravado e devolvido em UTC."""
from datetime import datetime, timedelta, timezone


def parece_agora_em_utc(texto):
    """Confere que o horário tem fuso e é, de fato, o de agora em UTC."""
    momento = datetime.fromisoformat(texto)
    assert momento.tzinfo is not None
    return abs(datetime.now(timezone.utc) - momento) < timedelta(minutes=1)


def registrar(client, condominio, unidade, headers):
    """Atalho para registrar uma encomenda."""
    return client.post(
        f"/condominios/{condominio['id']}/encomendas",
        json={"unidade_id": unidade["id"]},
        headers=headers,
    ).json()


def test_recebida_em_sai_em_utc(client, condominio, unidade, headers_porteiro):
    corpo = registrar(client, condominio, unidade, headers_porteiro)

    assert corpo["recebida_em"].endswith("Z")
    # Em UTC-3, um horário local erraria por 3 horas e este teste falharia
    assert parece_agora_em_utc(corpo["recebida_em"])


def test_retirada_em_sai_em_utc(client, condominio, unidade, headers_porteiro):
    encomenda = registrar(client, condominio, unidade, headers_porteiro)

    retirada = client.post(
        f"/condominios/{condominio['id']}/encomendas/codigo/"
        f"{encomenda['codigo_retirada']}/retirada",
        json={"retirado_por_nome": "Vizinho"},
        headers=headers_porteiro,
    ).json()

    assert retirada["retirada_em"].endswith("Z")
    assert parece_agora_em_utc(retirada["retirada_em"])