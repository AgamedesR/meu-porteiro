"""Testes das rotas de encomenda, incluindo a conferência pelo código.

Quem registra e confere é o porteiro do próprio condomínio; a listagem
também é aberta ao síndico e ao administrador.
"""


def registrar(client, condominio_id, headers, **campos):
    """Atalho para registrar uma encomenda nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/encomendas", json=campos, headers=headers
    )


def conferir(client, condominio_id, codigo, headers):
    """Atalho para conferir a encomenda de um código de retirada."""
    return client.get(
        f"/condominios/{condominio_id}/encomendas/codigo/{codigo}", headers=headers
    )


def cadastrar_unidade(client, condominio_id, numero, headers):
    """Atalho para cadastrar uma unidade nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/unidades",
        json={"andar": 9, "numero": numero},
        headers=headers,
    ).json()


def cadastrar_morador(client, condominio_id, unidade_id, nome, headers):
    """Atalho para cadastrar um morador nos testes."""
    return client.post(
        f"/condominios/{condominio_id}/moradores",
        json={"unidade_id": unidade_id, "nome": nome, "telefone": "83999990000"},
        headers=headers,
    ).json()


def test_porteiro_registra_encomenda_e_o_codigo_nao_aparece_na_resposta(
    client, condominio, unidade, headers_porteiro, codigo_da_encomenda
):
    resposta = registrar(
        client,
        condominio["id"],
        headers_porteiro,
        unidade_id=unidade["id"],
        transportadora="Correios",
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["status"] == "recebida"
    assert corpo["avisada_em"] is None
    # O código só o morador conhece: sai por mensagem, nunca na resposta
    assert "codigo_retirada" not in corpo
    codigo = codigo_da_encomenda(corpo["id"])
    assert len(codigo) == 4
    assert codigo.isdigit()


def test_registra_com_destinatario_da_unidade(
    client, condominio, unidade, headers_admin, headers_porteiro
):
    morador = cadastrar_morador(
        client, condominio["id"], unidade["id"], "Maria", headers_admin
    )

    resposta = registrar(
        client,
        condominio["id"],
        headers_porteiro,
        unidade_id=unidade["id"],
        destinatario_id=morador["id"],
    )

    assert resposta.status_code == 201
    assert resposta.json()["destinatario_id"] == morador["id"]


def test_destinatario_inexistente_devolve_404(
    client, condominio, unidade, headers_porteiro
):
    # O Swagger sugere destinatario_id=0; o zero conta como informado, e nao
    # como vazio, por isso a conferencia precisa rodar
    resposta = registrar(
        client,
        condominio["id"],
        headers_porteiro,
        unidade_id=unidade["id"],
        destinatario_id=0,
    )

    assert resposta.status_code == 404


def test_rejeita_destinatario_de_outra_unidade(
    client, condominio, unidade, headers_admin, headers_porteiro
):
    outra = cadastrar_unidade(client, condominio["id"], "902", headers_admin)
    morador_da_outra = cadastrar_morador(
        client, condominio["id"], outra["id"], "Carlos", headers_admin
    )

    resposta = registrar(
        client,
        condominio["id"],
        headers_porteiro,
        unidade_id=unidade["id"],
        destinatario_id=morador_da_outra["id"],
    )

    assert resposta.status_code == 404


def test_nao_registra_em_unidade_de_outro_condominio(
    client, condominio, unidade_do_outro, headers_porteiro
):
    resposta = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade_do_outro["id"]
    )

    assert resposta.status_code == 404


def test_ignora_status_enviado_pelo_cliente(
    client, condominio, unidade, headers_porteiro
):
    resposta = registrar(
        client,
        condominio["id"],
        headers_porteiro,
        unidade_id=unidade["id"],
        status="retirada",
        codigo_retirada="0000",
    )

    assert resposta.status_code == 201
    assert resposta.json()["status"] == "recebida"


def test_codigos_das_encomendas_abertas_nao_se_repetem(
    client, condominio, unidade, headers_porteiro, codigo_da_encomenda
):
    ids = [
        registrar(
            client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
        ).json()["id"]
        for _ in range(30)
    ]

    codigos = [codigo_da_encomenda(encomenda_id) for encomenda_id in ids]

    assert len(set(codigos)) == 30


def test_sindico_nao_registra_encomenda(client, condominio, unidade, headers_sindico):
    resposta = registrar(
        client, condominio["id"], headers_sindico, unidade_id=unidade["id"]
    )

    assert resposta.status_code == 403


def test_admin_nao_registra_encomenda(client, condominio, unidade, headers_admin):
    resposta = registrar(
        client, condominio["id"], headers_admin, unidade_id=unidade["id"]
    )

    assert resposta.status_code == 403


def test_porteiro_nao_registra_em_condominio_alheio_nem_inexistente(
    client, outro_condominio, headers_porteiro
):
    alheio = registrar(
        client, outro_condominio["id"], headers_porteiro, unidade_id=1
    )
    inexistente = registrar(client, 999, headers_porteiro, unidade_id=1)

    # Prédio de outro e prédio inexistente respondem exatamente igual
    assert alheio.status_code == inexistente.status_code == 404
    assert alheio.json() == inexistente.json()


def test_sem_login_devolve_401(client, condominio, unidade):
    base = f"/condominios/{condominio['id']}/encomendas"

    respostas = [
        client.post(base, json={"unidade_id": unidade["id"]}),
        client.get(base),
        client.get(f"{base}/codigo/4363"),
    ]

    assert [r.status_code for r in respostas] == [401, 401, 401]


def test_lista_so_as_encomendas_do_proprio_condominio(
    client,
    condominio,
    unidade,
    outro_condominio,
    unidade_do_outro,
    headers_porteiro,
    novo_usuario,
):
    porteiro_do_outro = novo_usuario(
        outro_condominio["id"], "porteiro", "porteiro.do.outro"
    )
    registrar(client, condominio["id"], headers_porteiro, unidade_id=unidade["id"])
    registrar(
        client,
        outro_condominio["id"],
        porteiro_do_outro,
        unidade_id=unidade_do_outro["id"],
    )

    resposta = client.get(
        f"/condominios/{condominio['id']}/encomendas", headers=headers_porteiro
    )

    assert len(resposta.json()) == 1
    assert resposta.json()[0]["condominio_id"] == condominio["id"]


def test_lista_mais_recentes_primeiro(client, condominio, unidade, headers_porteiro):
    primeira = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()
    segunda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()

    resposta = client.get(
        f"/condominios/{condominio['id']}/encomendas", headers=headers_porteiro
    )

    ids = [e["id"] for e in resposta.json()]
    assert ids == [segunda["id"], primeira["id"]]


def test_filtra_por_unidade(
    client, condominio, unidade, headers_admin, headers_porteiro
):
    outra = cadastrar_unidade(client, condominio["id"], "902", headers_admin)
    registrar(client, condominio["id"], headers_porteiro, unidade_id=unidade["id"])
    registrar(client, condominio["id"], headers_porteiro, unidade_id=outra["id"])

    resposta = client.get(
        f"/condominios/{condominio['id']}/encomendas",
        params={"unidade_id": outra["id"]},
        headers=headers_porteiro,
    )

    assert [e["unidade_id"] for e in resposta.json()] == [outra["id"]]


def test_sindico_e_admin_podem_listar(
    client, condominio, unidade, headers_porteiro, headers_sindico, headers_admin
):
    registrar(client, condominio["id"], headers_porteiro, unidade_id=unidade["id"])

    for headers in (headers_sindico, headers_admin):
        resposta = client.get(
            f"/condominios/{condominio['id']}/encomendas", headers=headers
        )

        assert resposta.status_code == 200
        assert len(resposta.json()) == 1


def test_confere_encomenda_pelo_codigo(
    client, condominio, unidade, headers_admin, headers_porteiro, codigo_da_encomenda
):
    maria = cadastrar_morador(
        client, condominio["id"], unidade["id"], "Maria", headers_admin
    )
    cadastrar_morador(client, condominio["id"], unidade["id"], "Ana", headers_admin)
    encomenda = registrar(
        client,
        condominio["id"],
        headers_porteiro,
        unidade_id=unidade["id"],
        destinatario_id=maria["id"],
        transportadora="Correios",
    ).json()
    codigo = codigo_da_encomenda(encomenda["id"])

    resposta = conferir(client, condominio["id"], codigo, headers_porteiro)

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["numero"] == "901"
    assert corpo["andar"] == 9
    assert corpo["destinatario"] == "Maria"
    assert corpo["transportadora"] == "Correios"
    assert [m["nome"] for m in corpo["moradores"]] == ["Ana", "Maria"]


def test_conferencia_nao_expoe_telefones(
    client, condominio, unidade, headers_admin, headers_porteiro, codigo_da_encomenda
):
    cadastrar_morador(client, condominio["id"], unidade["id"], "Maria", headers_admin)
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()
    codigo = codigo_da_encomenda(encomenda["id"])

    corpo = conferir(client, condominio["id"], codigo, headers_porteiro).json()

    assert corpo["moradores"]
    assert all("telefone" not in m for m in corpo["moradores"])


def test_usa_o_nome_da_etiqueta_quando_nao_ha_destinatario_cadastrado(
    client, condominio, unidade, headers_porteiro, codigo_da_encomenda
):
    encomenda = registrar(
        client,
        condominio["id"],
        headers_porteiro,
        unidade_id=unidade["id"],
        destinatario_nome="Joana (etiqueta)",
    ).json()
    codigo = codigo_da_encomenda(encomenda["id"])

    corpo = conferir(client, condominio["id"], codigo, headers_porteiro).json()

    assert corpo["destinatario"] == "Joana (etiqueta)"


def test_codigo_inexistente_devolve_404(client, condominio, headers_porteiro):
    # Sem nenhuma encomenda cadastrada, o código 0000 não pode existir
    resposta = conferir(client, condominio["id"], "0000", headers_porteiro)

    assert resposta.status_code == 404


def test_codigo_de_outro_condominio_nao_e_encontrado(
    client,
    condominio,
    unidade,
    outro_condominio,
    headers_porteiro,
    novo_usuario,
    codigo_da_encomenda,
):
    porteiro_do_outro = novo_usuario(
        outro_condominio["id"], "porteiro", "porteiro.do.outro"
    )
    encomenda = registrar(
        client, condominio["id"], headers_porteiro, unidade_id=unidade["id"]
    ).json()
    codigo = codigo_da_encomenda(encomenda["id"])

    resposta = conferir(client, outro_condominio["id"], codigo, porteiro_do_outro)

    assert resposta.status_code == 404


def test_rejeita_codigo_com_formato_invalido(client, condominio, headers_porteiro):
    # Sem o Swagger no meio, quem barra é o próprio servidor
    for codigo in ["12a4", "123", "12345"]:
        resposta = conferir(client, condominio["id"], codigo, headers_porteiro)

        assert resposta.status_code == 422


def test_sindico_nao_confere_codigo(client, condominio, headers_sindico):
    resposta = conferir(client, condominio["id"], "0000", headers_sindico)

    assert resposta.status_code == 403


def test_listagem_nao_expoe_o_codigo(
    client, condominio, unidade, headers_porteiro, headers_sindico, headers_admin
):
    registrar(client, condominio["id"], headers_porteiro, unidade_id=unidade["id"])

    for headers in (headers_porteiro, headers_sindico, headers_admin):
        lista = client.get(
            f"/condominios/{condominio['id']}/encomendas", headers=headers
        ).json()

        assert len(lista) == 1
        assert all("codigo_retirada" not in e for e in lista)