"""Regras de negócio da encomenda."""
import secrets
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.usuario import Usuario
from app.models.notificacao import Notificacao
from app.services import limite
from app.exceptions import Conflito, NaoEncontrado
from app.models.encomenda import Encomenda
from app.models.morador import Morador
from app.models.unidade import Unidade
from app.schemas.encomenda import AvisoLer, EncomendaConferencia, EncomendaCriar, EncomendaLer, EncomendaRegistrada, MoradorResumo
from app.services.aviso import avisar_moradores
from app.whatsapp import EnviadorDeMensagens
from app.services.comum import exigir_condominio

# Uma encomenda está "aberta" enquanto ainda não foi retirada
STATUS_ABERTOS = ("recebida", "avisada")
TENTATIVAS_DE_CODIGO = 20

# Depois de 5 códigos errados em 10 minutos, o porteiro fica bloqueado
MAXIMO_DE_FALHAS_DE_CODIGO = 5
JANELA_DE_CODIGO_EM_MINUTOS = 10


logger = logging.getLogger("meu_porteiro.encomenda")


def gerar_codigo_retirada(db: Session, condominio_id: int) -> str:
    """Sorteia um código de 4 dígitos que nenhuma encomenda aberta do
    condomínio esteja usando.
    """
    for _ in range(TENTATIVAS_DE_CODIGO):
        # secrets sorteia de forma imprevisível; o random comum não serve aqui
        codigo = f"{secrets.randbelow(10000):04d}"
        em_uso = db.scalar(
            select(Encomenda.id).where(
                Encomenda.condominio_id == condominio_id,
                Encomenda.codigo_retirada == codigo,
                Encomenda.status.in_(STATUS_ABERTOS),
            )
        )
        if em_uso is None:
            return codigo
    # Só chega aqui se quase todos os 10 mil códigos estiverem em uso
    raise Conflito("Não há códigos de retirada livres neste condomínio")


def _exigir_unidade(db: Session, condominio_id: int, unidade_id: int) -> None:
    """Levanta erro se a unidade não existir ou for de outro condomínio."""
    unidade = db.get(Unidade, unidade_id)
    # A mesma mensagem para "não existe" e "é de outro condomínio": quem
    # tenta adivinhar ids não descobre quais unidades existem em outros prédios
    if unidade is None or unidade.condominio_id != condominio_id:
        raise NaoEncontrado("Unidade não encontrada neste condomínio")


def _exigir_destinatario(db: Session, unidade_id: int, destinatario_id: int) -> None:
    """Levanta erro se o morador não for ativo e da unidade informada."""
    morador = db.get(Morador, destinatario_id)
    if morador is None or morador.unidade_id != unidade_id or not morador.ativo:
        raise NaoEncontrado("Destinatário não encontrado nesta unidade")


def registrar_encomenda(
    db: Session, condominio_id: int, dados: EncomendaCriar
) -> Encomenda:
    """Registra a chegada de uma encomenda e gera o código de retirada.

    Todas as conferências vêm antes de qualquer gravação: se uma falhar,
    nada é salvo.
    """
    exigir_condominio(db, condominio_id)
    _exigir_unidade(db, condominio_id, dados.unidade_id)
    # "is not None" e não "if dados.destinatario_id": o destinatário é
    # opcional, e só conferimos quando ele foi informado
    if dados.destinatario_id is not None:
        _exigir_destinatario(db, dados.unidade_id, dados.destinatario_id)

    encomenda = Encomenda(
        condominio_id=condominio_id,
        unidade_id=dados.unidade_id,
        destinatario_id=dados.destinatario_id,
        destinatario_nome=dados.destinatario_nome,
        transportadora=dados.transportadora,
        observacao=dados.observacao,
        codigo_retirada=gerar_codigo_retirada(db, condominio_id),
    )
    db.add(encomenda)
    db.commit()
    db.refresh(encomenda)
    return encomenda


def listar_encomendas(
    db: Session,
    condominio_id: int,
    unidade_id: int | None = None,
    apenas_abertas: bool = True,
) -> list[Encomenda]:
    """Lista as encomendas do condomínio, das mais recentes para as mais antigas."""
    exigir_condominio(db, condominio_id)
    consulta = (
        select(Encomenda)
        .where(Encomenda.condominio_id == condominio_id)
        # O id desempata encomendas registradas no mesmo instante
        .order_by(Encomenda.recebida_em.desc(), Encomenda.id.desc())
    )
    if unidade_id is not None:
        consulta = consulta.where(Encomenda.unidade_id == unidade_id)
    if apenas_abertas:
        consulta = consulta.where(Encomenda.status.in_(STATUS_ABERTOS))
    return list(db.scalars(consulta))


def encomenda_aberta_por_codigo(
    db: Session, condominio_id: int, codigo: str, porteiro: Usuario
) -> Encomenda:
    """Devolve a encomenda aberta do condomínio com esse código.

    Usada na conferência e na confirmação da retirada. Cada código errado
    conta como uma falha do porteiro; passando do limite, ele é bloqueado.
    """
    exigir_condominio(db, condominio_id)
    chave = f"porteiro:{porteiro.id}"
    limite.exigir_dentro_do_limite(
        db,
        "codigo",
        chave,
        MAXIMO_DE_FALHAS_DE_CODIGO,
        JANELA_DE_CODIGO_EM_MINUTOS,
    )

    encomenda = db.scalar(
        select(Encomenda).where(
            Encomenda.condominio_id == condominio_id,
            Encomenda.codigo_retirada == codigo,
            Encomenda.status.in_(STATUS_ABERTOS),
        )
    )
    if encomenda is None:
        # Um código certo NÃO zera as falhas: senão quem conhece um código
        # válido o usaria para zerar o contador e testar códigos para sempre
        limite.registrar_falha(db, "codigo", chave)
        # Mesma mensagem para código errado, já retirado ou de outro prédio
        raise NaoEncontrado("Código de retirada não encontrado")
    return encomenda


def buscar_aberta_por_codigo(
    db: Session, condominio_id: int, codigo: str, porteiro: Usuario
) -> EncomendaConferencia:
    """Monta o que o porteiro vê ao digitar um código de retirada.

    Só enxerga encomendas abertas do próprio condomínio: um código já
    retirado, ou de outro prédio, é tratado como inexistente.
    """
    encomenda = encomenda_aberta_por_codigo(db, condominio_id, codigo, porteiro)

    unidade = encomenda.unidade
    # Prefere o nome cadastrado do morador; senão, o texto da etiqueta
    if encomenda.destinatario is not None:
        destinatario = encomenda.destinatario.nome
    else:
        destinatario = encomenda.destinatario_nome

    # Só os moradores ativos, em ordem alfabética
    ativos = sorted((m for m in unidade.moradores if m.ativo), key=lambda m: m.nome)
    return EncomendaConferencia(
        id=encomenda.id,
        andar=unidade.andar,
        numero=unidade.numero,
        destinatario=destinatario,
        transportadora=encomenda.transportadora,
        observacao=encomenda.observacao,
        recebida_em=encomenda.recebida_em,
        moradores=[MoradorResumo(id=m.id, nome=m.nome) for m in ativos],
    )


def registrar_e_avisar(
    db: Session,
    condominio_id: int,
    dados: EncomendaCriar,
    enviador: EnviadorDeMensagens,
) -> EncomendaRegistrada:
    """Registra a encomenda e avisa os moradores.

    O registro vem primeiro e já está gravado quando o aviso começa: nenhuma
    falha de aviso desfaz uma encomenda que de fato chegou.
    """
    encomenda = registrar_encomenda(db, condominio_id, dados)

    try:
        avisar_moradores(db, encomenda, enviador)
    except Exception:
        # Aqui a captura ampla é de propósito. Uma falha esperada de envio já
        # vira registro dentro de avisar_moradores; este é o erro inesperado
        # (um bug, o canal fora do ar). A encomenda já está na portaria, e
        # devolver erro faria o porteiro registrar de novo, duplicando.
        # A notificação fica "pendente" e o erro vai para o log.
        logger.exception("Erro inesperado ao avisar a encomenda %s", encomenda.id)
        db.rollback()

    notificacoes = list(
        db.scalars(
            select(Notificacao)
            .where(Notificacao.encomenda_id == encomenda.id)
            .order_by(Notificacao.id)
        )
    )
    avisos = [AvisoLer(morador=n.morador.nome, status=n.status) for n in notificacoes]
    base = EncomendaLer.model_validate(encomenda)
    return EncomendaRegistrada(**base.model_dump(), avisos=avisos)