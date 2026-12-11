"""Regras de negócio do usuário (porteiro, síndico e administrador)."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exceptions import Conflito, NaoEncontrado, SemPermissao
from app.models.usuario import Usuario
from app.schemas.usuario import AdminCriar, UsuarioCriar
from app.seguranca import gerar_hash
from app.services.comum import exigir_condominio


def _gravar(db: Session, usuario: Usuario) -> Usuario:
    """Grava o usuário. O login é único no sistema inteiro: o banco decide."""
    db.add(usuario)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflito("Este login já está em uso")
    db.refresh(usuario)
    return usuario


def criar_usuario(
    db: Session, condominio_id: int, dados: UsuarioCriar, criador: Usuario
) -> Usuario:
    """Cadastra um porteiro ou síndico no condomínio, guardando só o hash.

    Privilégio mínimo: o síndico só cadastra porteiros; síndicos são
    cadastrados por administradores.
    """
    if dados.papel == "sindico" and criador.papel != "admin":
        raise SemPermissao("Só administradores cadastram síndicos")
    exigir_condominio(db, condominio_id)
    return _gravar(
        db,
        Usuario(
            condominio_id=condominio_id,
            nome=dados.nome,
            papel=dados.papel,
            login=dados.login,
            senha_hash=gerar_hash(dados.senha),
        ),
    )


def criar_admin(db: Session, dados: AdminCriar) -> Usuario:
    """Cria um administrador da plataforma, que não pertence a condomínio nenhum.

    Não há rota HTTP para isso: o primeiro administrador nasce no terminal.
    """
    return _gravar(
        db,
        Usuario(
            condominio_id=None,
            nome=dados.nome,
            papel="admin",
            login=dados.login,
            senha_hash=gerar_hash(dados.senha),
        ),
    )


def listar_usuarios(
    db: Session, condominio_id: int, apenas_ativos: bool = True
) -> list[Usuario]:
    """Lista os usuários do condomínio, em ordem alfabética."""
    exigir_condominio(db, condominio_id)
    consulta = (
        select(Usuario)
        .where(Usuario.condominio_id == condominio_id)
        .order_by(Usuario.nome)
    )
    if apenas_ativos:
        consulta = consulta.where(Usuario.ativo.is_(True))
    return list(db.scalars(consulta))


def definir_ativo(
    db: Session,
    condominio_id: int,
    usuario_id: int,
    ativo: bool,
    quem_altera: Usuario,
) -> Usuario:
    """Liga ou desliga o acesso de um usuário do condomínio.

    Desativar não apaga nada: o histórico (quem entregou cada encomenda)
    continua apontando para o usuário. O token que ele já tinha deixa de
    valer na chamada seguinte, porque o sistema relê o usuário a cada
    requisição.
    """
    exigir_condominio(db, condominio_id)
    usuario = db.get(Usuario, usuario_id)
    if usuario is None or usuario.condominio_id != condominio_id:
        raise NaoEncontrado("Usuário não encontrado neste condomínio")
    # Evita a pessoa se trancar do lado de fora
    if usuario.id == quem_altera.id:
        raise SemPermissao("Você não pode alterar o seu próprio acesso")
    # Privilégio mínimo: síndicos são gerenciados por administradores
    if usuario.papel == "sindico" and quem_altera.papel != "admin":
        raise SemPermissao("Só administradores alteram o acesso de síndicos")
    usuario.ativo = ativo
    db.commit()
    db.refresh(usuario)
    return usuario