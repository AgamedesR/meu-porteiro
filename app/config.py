"""Configurações da aplicação, lidas do arquivo .env."""
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./meu_porteiro.db"
    # Sem valor padrão de propósito: o sistema não sobe sem uma chave configurada,
    # e o mínimo de 32 caracteres barra chaves fracas
    secret_key: str = Field(min_length=32)
    token_expira_em_minutos: int = 480
    # Só para desenvolvimento: finge o envio de WhatsApp e liga a caixa de
    # entrada simulada. Desligado por padrão, para um servidor esquecido sem
    # essa configuração nunca fingir que avisou os moradores
    simulador_ativo: bool = False
    # Endereço e senha do gateway de WhatsApp, o serviço que mantém a sessão do
    # número. Vazio quer dizer "sem gateway"
    whatsapp_gateway_url: str = ""
    whatsapp_gateway_token: str = ""
    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()