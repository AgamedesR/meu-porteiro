"""Gateway de WhatsApp de mentira, para testar o Meu Porteiro sem WhatsApp.

Uso (em um segundo terminal): uvicorn gateway_falso:app --port 3000
Imprime cada mensagem recebida e responde ok, como o gateway de verdade faria.
"""
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

TOKEN = "segredo-de-teste"

app = FastAPI(title="Gateway falso")


class Mensagem(BaseModel):
    telefone: str
    texto: str


@app.post("/enviar")
def enviar(mensagem: Mensagem, authorization: str | None = Header(default=None)):
    if authorization != f"Bearer {TOKEN}":
        raise HTTPException(status_code=401, detail="Token inválido")
    print(f"[gateway falso] para {mensagem.telefone}: {mensagem.texto}")
    return {"ok": True}