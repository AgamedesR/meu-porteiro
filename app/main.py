"""Ponto de entrada da API do Meu Porteiro.

Cria a aplicação FastAPI e registra os routers de cada recurso.
"""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.exceptions import Conflito, NaoAutenticado, NaoEncontrado
from app.routers import auth, condominio, encomeda, morador, unidade, usuario

app = FastAPI(title="Meu Porteiro")


@app.exception_handler(NaoEncontrado)
async def tratar_nao_encontrado(request: Request, exc: NaoEncontrado):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(Conflito)
async def tratar_conflito(request: Request, exc: Conflito):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(NaoAutenticado)
async def tratar_nao_autenticado(request: Request, exc: NaoAutenticado):
    """Traduz o erro de negócio 'não autenticado' em resposta 401."""
    return JSONResponse(
        status_code=401,
        content={"detail": str(exc)},
        # Exigido pelo padrão HTTP: diz ao cliente como se autenticar
        headers={"WWW-Authenticate": "Bearer"},
    )


app.include_router(condominio.router)
app.include_router(unidade.router)
app.include_router(morador.router)
app.include_router(usuario.router)
app.include_router(encomeda.router)
app.include_router(auth.router)

@app.get("/saude")
def saude():
    """Verifica se a API está no ar."""
    return {"status": "ok"}

