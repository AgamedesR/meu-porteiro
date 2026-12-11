"""Regras de negócio da retirada de encomendas.

Confirmar uma retirada altera duas coisas (cria a Retirada e muda o status
da encomenda) em uma única transação: ou as duas são gravadas, ou nenhuma.
"""
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exceptions import Conflito, NaoEncontrado, SemPermissao
from app.models.morador import Morador
from app.models.retirada import Retirada
from app.models.usuario import Usuario
from app.schemas.retirada import RetiradaCriar
from app.services.encomenda import encomenda_aberta_por_codigo


def confirmar_retirada(
    db: Session,
    condominio_id: int,
    codigo: str,
    dados: RetiradaCriar,
    porteiro: Usuario,
) -> Retirada:
    """Registra que a encomenda do código foi entregue e a marca como retirada.

    O porteiro é quem está logado: ele vem da autenticação, e nunca do
    corpo da requisição, para o histórico de entregas ser confiável.
    """
    # A dependência já garante isto na API; repetimos aqui para a regra
    # valer também para qualquer outro chamador do service
    if (
        porteiro.papel != "porteiro"
        or porteiro.condominio_id != condominio_id
        or not porteiro.ativo
    ):
        raise SemPermissao("Só o porteiro do condomínio confirma retiradas")

    encomenda = encomenda_aberta_por_codigo(db, condominio_id, codigo, porteiro)

    if dados.retirado_por_morador_id is not None:
        morador = db.get(Morador, dados.retirado_por_morador_id)
        if (
            morador is None
            or morador.unidade_id != encomenda.unidade_id
            or not morador.ativo
        ):
            raise NaoEncontrado("Morador não encontrado nesta unidade")

    retirada = Retirada(
        encomenda_id=encomenda.id,
        porteiro_id=porteiro.id,
        retirado_por_morador_id=dados.retirado_por_morador_id,
        retirado_por_nome=dados.retirado_por_nome,
    )
    # As duas alterações ficam em espera na sessão até o commit
    db.add(retirada)
    encomenda.status = "retirada"
    try:
        db.commit()
    except IntegrityError:
        # Já existe uma retirada desta encomenda (o UniqueConstraint do banco
        # recusou). O rollback desfaz também a mudança de status
        db.rollback()
        raise Conflito("Esta encomenda já foi retirada")
    db.refresh(retirada)
    return retirada