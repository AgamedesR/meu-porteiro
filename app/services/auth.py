"""Regras de autenticação: conferir login e senha."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import NaoAutenticado
from app.models.usuario import Usuario
from app.seguranca import gastar_tempo_de_verificacao, verificar_senha

# A mesma mensagem para qualquer falha: quem erra não descobre se o login existe
MENSAGEM_DE_FALHA = "Login ou senha incorretos"


def autenticar(db: Session, login: str, senha: str) -> Usuario:
    """Devolve o usuário se o login e a senha conferirem e ele estiver ativo."""
    usuario = db.scalar(select(Usuario).where(Usuario.login == login.strip().lower()))
    if usuario is None:
        gastar_tempo_de_verificacao(senha)
        raise NaoAutenticado(MENSAGEM_DE_FALHA)
    # A senha é conferida antes do 'ativo', para o tempo não revelar nada
    if not verificar_senha(senha, usuario.senha_hash) or not usuario.ativo:
        raise NaoAutenticado(MENSAGEM_DE_FALHA)
    return usuario