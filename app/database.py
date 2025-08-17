from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from .config import settings

# Para psycopg3, use postgresql+psycopg no lugar de postgresql
DATABASE_URL = settings.DATABASE_URL
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

# Criar engine do banco de dados
engine = create_engine(
    DATABASE_URL,
    echo=settings.DEBUG,  # Mostra SQL queries no console quando DEBUG=True
    pool_pre_ping=True,   # Verifica conexões antes de usar
    pool_recycle=300      # Recicla conexões a cada 5 minutos
)

# Criar session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base para os modelos
Base = declarative_base()

# Dependency para obter sessão do banco
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Função para criar todas as tabelas
def create_tables():
    Base.metadata.create_all(bind=engine)