"""Dependências compartilhadas pelas rotas: quem está chamando e o que pode."""
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.exceptions import NaoAutenticado, NaoEncontrado, SemPermissao
from app.models.usuario import Usuario
from app.seguranca import ler_token

# tokenUrl diz ao /docs onde fazer o login. O esquema lê o cabeçalho
# "Authorization: Bearer <token>" de cada requisição. Com auto_error=False,
# a ausência do token chega aqui como None, e a mensagem de erro fica
# em um lugar só (a nossa, em português)
esquema_oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

MENSAGEM_DE_FALHA = "Credenciais inválidas"
MENSAGEM_SEM_PERMISSAO = "Você não tem permissão para esta ação"


def usuario_atual(
    token: str | None = Depends(esquema_oauth2),
    db: Session = Depends(get_db),
) -> Usuario:
    """Descobre quem está chamando a partir do token da requisição."""
    usuario_id = ler_token(token) if token else None
    if usuario_id is None:
        raise NaoAutenticado(MENSAGEM_DE_FALHA)

    usuario = db.get(Usuario, usuario_id)
    # Relê o usuário a cada chamada: desativar alguém vale na hora,
    # sem esperar o token expirar
    if usuario is None or not usuario.ativo:
        raise NaoAutenticado(MENSAGEM_DE_FALHA)
    return usuario


def exigir_admin(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
    """Exige um administrador da plataforma."""
    if usuario.papel != "admin":
        raise SemPermissao(MENSAGEM_SEM_PERMISSAO)
    return usuario


def exigir_papel_no_condominio(*papeis: str):
    """Cria uma dependência que exige um dos papéis, no condomínio da URL.

    Uso: Depends(exigir_papel_no_condominio("sindico", "admin"))
    """

    def verificar(
        condominio_id: int, usuario: Usuario = Depends(usuario_atual)
    ) -> Usuario:
        # Primeiro o papel: a resposta é a mesma exista o prédio ou não
        if usuario.papel not in papeis:
            raise SemPermissao(MENSAGEM_SEM_PERMISSAO)
        # Depois o prédio: o admin atua em qualquer um; os demais, só no seu.
        # O mesmo 404 de um prédio inexistente, para não revelar que ele existe
        if usuario.papel != "admin" and usuario.condominio_id != condominio_id:
            raise NaoEncontrado("Condomínio não encontrado")
        return usuario

    return verificar

# Respostas de erro comuns às rotas de um condomínio, para a documentação do /docs
RESPOSTAS_DE_ACESSO = {
    401: {"description": "Não autenticado"},
    403: {"description": "Papel sem permissão para esta ação"},
    404: {"description": "Condomínio não encontrado (ou de outro prédio)"},
}