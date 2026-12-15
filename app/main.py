"""Ponto de entrada da API do Meu Porteiro.

Cria a aplicação FastAPI e registra os routers de cada recurso.
"""
import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.exceptions import Conflito, MuitasTentativas, NaoAutenticado, NaoEncontrado, SemPermissao
from app.config import settings
from app.routers import auth, condominio, encomenda, morador, simulador, unidade, usuario


def _configurar_logs() -> None:
    """Mostra no terminal os logs do projeto (inclusive o WhatsApp simulado)."""
    logger = logging.getLogger("meu_porteiro")
    if not logger.handlers:
        manipulador = logging.StreamHandler()
        manipulador.setFormatter(
            logging.Formatter("%(levelname)s:     %(name)s: %(message)s")
        )
        logger.addHandler(manipulador)
    logger.setLevel(logging.INFO)


_configurar_logs()


app = FastAPI(title="Meu Porteiro")


@app.exception_handler(Conflito)
async def tratar_conflito(request: Request, exc: Conflito):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(MuitasTentativas)
async def tratar_muitas_tentativas(request: Request, exc: MuitasTentativas):
    """Traduz o erro de negócio 'muitas tentativas' em resposta 429."""
    return JSONResponse(
        status_code=429,
        content={"detail": str(exc)},
        # Diz ao cliente em quantos segundos ele pode tentar de novo
        headers={"Retry-After": str(exc.espera_em_segundos)},
    )


@app.exception_handler(NaoAutenticado)
async def tratar_nao_autenticado(request: Request, exc: NaoAutenticado):
    """Traduz o erro de negócio 'não autenticado' em resposta 401."""
    return JSONResponse(
        status_code=401,
        content={"detail": str(exc)},
        # Exigido pelo padrão HTTP: diz ao cliente como se autenticar
        headers={"WWW-Authenticate": "Bearer"},
    )


@app.exception_handler(NaoEncontrado)
async def tratar_nao_encontrado(request: Request, exc: NaoEncontrado):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(SemPermissao)
async def tratar_sem_permissao(request: Request, exc: SemPermissao):
    """Traduz o erro de negócio 'sem permissão' em resposta 403."""
    return JSONResponse(status_code=403, content={"detail": str(exc)})


app.include_router(condominio.router)
app.include_router(unidade.router)
app.include_router(morador.router)
app.include_router(usuario.router)
app.include_router(encomenda.router)
app.include_router(auth.router)

# A caixa de entrada do WhatsApp simulado só existe com o simulador ligado
if settings.simulador_ativo:
    app.include_router(simulador.router)


@app.get("/saude")
def saude():
    """Verifica se a API está no ar."""
    return {"status": "ok"}

