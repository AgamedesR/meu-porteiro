"""Testes do hash de senhas."""
from app.seguranca import gerar_hash, verificar_senha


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