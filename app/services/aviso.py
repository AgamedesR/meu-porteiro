"""Aviso aos moradores quando chega uma encomenda.

O envio acontece DEPOIS de a encomenda estar gravada. Cada mensagem vira uma
linha em `notificacoes` antes de ser enviada ("pendente") e é atualizada com o
resultado, então nenhuma tentativa se perde, mesmo se o envio falhar.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.encomenda import Encomenda
from app.models.morador import Morador
from app.models.notificacao import Notificacao
from app.tempo import agora_utc
from app.whatsapp import EnviadorDeMensagens, FalhaNoEnvio


def telefone_internacional(telefone: str) -> str:
    """Põe o telefone no formato do WhatsApp: código do país e só dígitos.

    O cadastro aceita de 10 a 13 dígitos. Com 10 ou 11 (DDD + número), falta o
    código do país (55); com 12 ou 13, ele já veio.
    """
    return telefone if len(telefone) >= 12 else f"55{telefone}"


def quem_avisar(db: Session, encomenda: Encomenda) -> tuple[list[Morador], bool]:
    """Devolve os moradores a avisar e se o aviso vai para todos da unidade."""
    ativos = list(
        db.scalars(
            select(Morador)
            .where(Morador.unidade_id == encomenda.unidade_id, Morador.ativo.is_(True))
            .order_by(Morador.nome)
        )
    )
    destinatario = encomenda.destinatario
    # Modo discreto: só o destinatário agora (a escalada para os demais virá depois)
    if (
        encomenda.condominio.modo_aviso == "destinatario_primeiro"
        and destinatario is not None
        and destinatario.ativo
    ):
        return [destinatario], False
    return ativos, True


def montar_mensagem(encomenda: Encomenda, para_todos: bool) -> str:
    """Escreve o texto do aviso, com o código de retirada."""
    unidade = encomenda.unidade
    if encomenda.destinatario is not None:
        quem = f"*{encomenda.destinatario.nome}* (apto {unidade.numero})"
    elif encomenda.destinatario_nome:
        quem = f"*{encomenda.destinatario_nome}* (apto {unidade.numero})"
    else:
        quem = f"o *apto {unidade.numero}*"

    texto = f"Chegou uma encomenda para {quem} no {encomenda.condominio.nome}"
    if encomenda.transportadora:
        texto += f", via {encomenda.transportadora}"
    texto += f". Para retirar, informe ao porteiro o código *{encomenda.codigo_retirada}*."
    if para_todos:
        texto += " Qualquer morador do apartamento pode retirar."
    return texto


def avisar_moradores(
    db: Session,
    encomenda: Encomenda,
    enviador: EnviadorDeMensagens,
    moradores: list[Morador] | None = None,
    para_todos: bool = True,
) -> list[Notificacao]:
    """Avisa os moradores da encomenda e registra o resultado de cada tentativa.

    Sem `moradores`, avisa quem o modo de aviso do condomínio manda avisar. No
    reenvio, quem chama passa a lista escolhida (e se o aviso vale para todos
    da unidade, o que muda o texto).

    Uma falha de envio não levanta erro: fica registrada na notificação, e os
    outros moradores continuam sendo avisados. Um erro inesperado do enviador
    interrompe o processo e deixa a notificação "pendente", para ser reenviada.
    """
    if moradores is None:
        moradores, para_todos = quem_avisar(db, encomenda)
    texto = montar_mensagem(encomenda, para_todos)

    notificacoes = []
    for morador in moradores:
        notificacao = Notificacao(
            encomenda_id=encomenda.id,
            morador_id=morador.id,
            telefone=telefone_internacional(morador.telefone),
            canal=enviador.canal,
            texto=texto,
        )
        # Grava antes de enviar: a tentativa fica registrada mesmo se algo quebrar
        db.add(notificacao)
        db.commit()
        try:
            enviador.enviar(notificacao.telefone, notificacao.texto)
        except FalhaNoEnvio as erro:
            notificacao.status = "falhou"
            notificacao.erro = str(erro)[:300]
        else:
            notificacao.status = "enviada"
            notificacao.enviada_em = agora_utc()
        db.commit()
        notificacoes.append(notificacao)

    # A encomenda só conta como avisada se pelo menos uma mensagem saiu
    if encomenda.status == "recebida" and any(n.status == "enviada" for n in notificacoes):
        encomenda.status = "avisada"
        encomenda.avisada_em = agora_utc()
        db.commit()
    return notificacoes