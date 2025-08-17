from decouple import config
import os

class Settings:
    # Configurações do banco de dados
    DATABASE_URL: str = config("DATABASE_URL")
    
    # Configurações da API
    API_HOST: str = config("API_HOST", default="0.0.0.0")
    API_PORT: int = config("API_PORT", default=8000, cast=int)
    DEBUG: bool = config("DEBUG", default=False, cast=bool)
    
    # Segurança
    SECRET_KEY: str = config("SECRET_KEY", default="your-secret-key-here")
    ALGORITHM: str = config("ALGORITHM", default="HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = config("ACCESS_TOKEN_EXPIRE_MINUTES", default=30, cast=int)
    
    # Google OAuth
    GOOGLE_CLIENT_ID: str = config("GOOGLE_CLIENT_ID", default="")
    GOOGLE_CLIENT_SECRET: str = config("GOOGLE_CLIENT_SECRET", default="")
    
    # Emails autorizados
    AUTHORIZED_EMAILS: str = config("AUTHORIZED_EMAILS", default="")
    
    # Configurações AWS
    AWS_ACCESS_KEY_ID: str = config("AWS_ACCESS_KEY_ID", default="")
    AWS_SECRET_ACCESS_KEY: str = config("AWS_SECRET_ACCESS_KEY", default="")
    AWS_REGION: str = config("AWS_REGION", default="us-east-1")
    
    # Configurações da aplicação
    PROJECT_NAME: str = "Dashboard Financeiro"
    VERSION: str = "1.0.0"
    DESCRIPTION: str = "API para controle financeiro empresarial"

settings = Settings()