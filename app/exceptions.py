"""Erros de regra de negócio.

São levantados pelos services, que não conhecem HTTP. A tradução para
códigos de resposta (404, 409...) é feita no main.py.
"""

class ErroDeDominio(Exception):
    """Base de todos os erros de regra de negócio"""

class NaoEncontrado(ErroDeDominio):
    """O recurso pedido não existe"""

class Conflito(ErroDeDominio):
    """A operação entra em conflito com algo que já existe."""

class NaoAutenticado(ErroDeDominio):
    """As credenciais não conferem ou o acesso exige login."""

class SemPermissao(ErroDeDominio):
    """O usuário está autenticado, mas não pode fazer esta ação."""

class MuitasTentativas(ErroDeDominio):
    """Passou do limite de tentativas: é preciso esperar."""

    def __init__(
        self,
        espera_em_segundos: int,
        mensagem: str = "Muitas tentativas erradas. Tente novamente mais tarde",
    ):
        self.espera_em_segundos = espera_em_segundos
        super().__init__(mensagem)