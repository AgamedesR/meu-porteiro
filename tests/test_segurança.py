"""Testes do hash de senhas."""
from datetime import datetime, timedelta, timezone

import jwt

from app.config import settings
from app.seguranca import criar_token_de_acesso, gerar_hash, ler_token, verificar_senha


def test_hash_nao_guarda_a_senha_em_texto():
    senha_hash = gerar_hash("segredo123")

    assert "segredo123" not in senha_hash
    assert senha_hash.startswith("$argon2")


def test_mesma_senha_gera_hashes_diferentes():
    # O sal aleatório faz cada hash ser único
    assert gerar_hash("segredo123") != gerar_hash("segredo123")


def test_confere_a_senha_certa_e_recusa_a_errada():
    senha_hash = gerar_hash("segredo123")

    assert verificar_senha("segredo123", senha_hash) is True
    assert verificar_senha("segredo124", senha_hash) is False


def test_token_guarda_o_id_do_usuario():
    token = criar_token_de_acesso(42)

    assert ler_token(token) == 42


def test_recusa_token_adulterado():
    token = criar_token_de_acesso(42)
    # Troca um caractere no meio da assinatura
    posicao = len(token) - 5
    trocado = "A" if token[posicao] != "A" else "B"
    adulterado = token[:posicao] + trocado + token[posicao + 1 :]

    assert ler_token(adulterado) is None


def test_recusa_token_assinado_com_outra_chave():
    falso = jwt.encode(
        {"sub": "42", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        "uma-chave-que-o-servidor-nao-conhece-0123456789",
        algorithm="HS256",
    )

    assert ler_token(falso) is None


def test_recusa_token_expirado():
    passado = datetime.now(timezone.utc) - timedelta(minutes=1)
    expirado = jwt.encode(
        {"sub": "42", "exp": passado}, settings.secret_key, algorithm="HS256"
    )

    assert ler_token(expirado) is None