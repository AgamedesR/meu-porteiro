"""Rotas HTTP das encomendas, aninhadas dentro do condomínio.

Só recebe a requisição, chama o service e devolve a resposta.
Registrar, conferir e retirar são do porteiro; a listagem também é aberta
ao síndico e ao administrador.
"""
from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencias import RESPOSTAS_DE_ACESSO, exigir_papel_no_condominio
from app.models.usuario import Usuario
from app.schemas.encomenda import EncomendaConferencia, EncomendaCriar, EncomendaLer, EncomendaRegistrada, ReenvioLer
from app.services import reenvio as service_reenvio
from app.whatsapp import EnviadorDeMensagens, obter_enviador
from app.schemas.retirada import RetiradaCriar, RetiradaLer
from app.services import encomenda as service
from app.services import retirada as service_retirada

router = APIRouter(
    prefix="/condominios/{condominio_id}/encomendas", tags=["encomendas"]
)

# Exigências reutilizadas pelas rotas abaixo
SO_PORTEIRO = Depends(exigir_papel_no_condominio("porteiro"))
TODA_A_EQUIPE = Depends(exigir_papel_no_condominio("admin", "sindico", "porteiro"))


@router.post(
    "",
    response_model=EncomendaRegistrada,
    status_code=status.HTTP_201_CREATED,
    dependencies=[SO_PORTEIRO],
    responses={
        **RESPOSTAS_DE_ACESSO,
        404: {"description": "Condomínio, unidade ou destinatário não encontrados"},
        409: {"description": "Sem códigos de retirada livres"},
    },
)
def registrar(
    condominio_id: int,
    dados: EncomendaCriar,
    db: Session = Depends(get_db),
    enviador: EnviadorDeMensagens = Depends(obter_enviador),
):
    """Registra a chegada, gera o código e avisa os moradores por WhatsApp.

    A encomenda é gravada primeiro. Se o aviso falhar, ela continua
    registrada, e a resposta diz quem não foi avisado.
    """
    return service.registrar_e_avisar(db, condominio_id, dados, enviador)


@router.get(
    "",
    response_model=list[EncomendaLer],
    dependencies=[TODA_A_EQUIPE],
    responses=RESPOSTAS_DE_ACESSO,
)
def listar(
    condominio_id: int,
    unidade_id: int | None = None,
    apenas_abertas: bool = True,
    db: Session = Depends(get_db),
):
    """Lista as encomendas do condomínio.

    Filtros opcionais: ?unidade_id=1 e ?apenas_abertas=false.
    """
    return service.listar_encomendas(db, condominio_id, unidade_id, apenas_abertas)


@router.get(
    "/codigo/{codigo}",
    response_model=EncomendaConferencia,
    responses={
        **RESPOSTAS_DE_ACESSO,
        404: {"description": "Condomínio ou código não encontrados"},
        429: {"description": "Muitos códigos errados"},
    },
)
def conferir_por_codigo(
    condominio_id: int,
    porteiro: Usuario = SO_PORTEIRO,
    codigo: str = Path(pattern=r"^\d{4}$"),
    db: Session = Depends(get_db),
):
    """Mostra a encomenda de um código de retirada, para o porteiro conferir.

    Só leitura: não altera nada. A retirada é confirmada em outra rota.
    """
    return service.buscar_aberta_por_codigo(db, condominio_id, codigo, porteiro)


@router.post(
    "/codigo/{codigo}/retirada",
    response_model=RetiradaLer,
    status_code=status.HTTP_201_CREATED,
    responses={
        **RESPOSTAS_DE_ACESSO,
        404: {"description": "Código ou morador não encontrados"},
        409: {"description": "Encomenda já retirada"},
        429: {"description": "Muitos códigos errados"},
    },
)
def confirmar_retirada(
    condominio_id: int,
    dados: RetiradaCriar,
    porteiro: Usuario = SO_PORTEIRO,
    codigo: str = Path(pattern=r"^\d{4}$"),
    db: Session = Depends(get_db),
):
    """Confirma a entrega: registra a retirada e marca a encomenda como retirada.

    O porteiro registrado é quem está logado.
    """
    return service_retirada.confirmar_retirada(
        db, condominio_id, codigo, dados, porteiro
    )


@router.post(
    "/{encomenda_id}/avisos",
    response_model=ReenvioLer,
    dependencies=[SO_PORTEIRO],
    responses={
        **RESPOSTAS_DE_ACESSO,
        404: {"description": "Condomínio ou encomenda não encontrados"},
        409: {"description": "Encomenda já retirada, ou ninguém a avisar"},
        429: {"description": "Reenvio cedo demais; veja o cabeçalho Retry-After"},
    },
)
def reenviar_aviso(
    condominio_id: int,
    encomenda_id: int,
    apenas_quem_falta: bool = True,
    db: Session = Depends(get_db),
    enviador: EnviadorDeMensagens = Depends(obter_enviador),
):
    """Reenvia o aviso aos moradores de uma encomenda aberta.

    Por padrão, avisa só quem ainda não recebeu nenhuma mensagem ("tentar de
    novo"). Com ?apenas_quem_falta=false, avisa todos de novo, respeitando um
    intervalo mínimo entre os avisos e o limite de avisos por morador.
    """
    return service_reenvio.reenviar_aviso(
        db, condominio_id, encomenda_id, apenas_quem_falta, enviador
    )