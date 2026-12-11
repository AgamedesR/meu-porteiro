"""Regras de autenticação: conferir login e senha."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import NaoAutenticado
from app.models.usuario import Usuario
from app.seguranca import gastar_tempo_de_verificacao, verificar_senha
from app.services import limite

# A mesma mensagem para qualquer falha: quem erra não descobre se o login existe
MENSAGEM_DE_FALHA = "Login ou senha incorretos"

# Depois de 5 erros em 15 minutos, o login fica bloqueado até as falhas vencerem
MAXIMO_DE_FALHAS = 5
JANELA_EM_MINUTOS = 15


def autenticar(db: Session, login: str, senha: str) -> Usuario:
    """Devolve o usuário se o login e a senha conferirem e ele estiver ativo."""
    login = login.strip().lower()
    # A chave é cortada no tamanho da coluna, para um login enorme não dar erro
    chave = login[:100]

    # O bloqueio vem primeiro: um login bloqueado nem gasta o tempo do hash
    limite.exigir_dentro_do_limite(
        db, "login", chave, MAXIMO_DE_FALHAS, JANELA_EM_MINUTOS
    )

    usuario = db.scalar(select(Usuario).where(Usuario.login == login))
    if usuario is None:
        gastar_tempo_de_verificacao(senha)
        # Login inexistente também conta: senão o bloqueio revelaria quais existem
        limite.registrar_falha(db, "login", chave)
        raise NaoAutenticado(MENSAGEM_DE_FALHA)

    # A senha é conferida antes do 'ativo', para o tempo não revelar nada
    if not verificar_senha(senha, usuario.senha_hash) or not usuario.ativo:
        limite.registrar_falha(db, "login", chave)
        raise NaoAutenticado(MENSAGEM_DE_FALHA)

    # Entrou: as falhas anteriores deixam de contar
    limite.limpar_falhas(db, "login", chave)
    return usuario