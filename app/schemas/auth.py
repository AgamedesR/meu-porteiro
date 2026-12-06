"""Schemas da autenticação."""
from pydantic import BaseModel


class Token(BaseModel):
    """O token que o login devolve."""

    access_token: str
    token_type: str = "bearer" 
    #"bearer" = "portador": diz que quem carrega o token é tratado como o dono dele, como um crachá. 
    # Por isso o token só deve trafegar por HTTPS.