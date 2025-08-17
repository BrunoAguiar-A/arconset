from sqlalchemy import Column, Integer, String, DateTime, Numeric, ForeignKey, Boolean, Text, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from ..database import Base
import enum

class StatusObra(enum.Enum):
    ORCAMENTO = "orcamento"
    APROVADA = "aprovada"
    EM_ANDAMENTO = "em_andamento"
    PAUSADA = "pausada"
    FINALIZADA = "finalizada"
    CANCELADA = "cancelada"

class TipoServico(enum.Enum):
    INSTALACAO = "instalacao"
    MANUTENCAO = "manutencao"
    REPARO = "reparo"
    LIMPEZA = "limpeza"
    TROCA_EQUIPAMENTO = "troca_equipamento"

class Obra(Base):
    __tablename__ = "obras"

    id = Column(Integer, primary_key=True, index=True)
    
    # Informações básicas
    titulo = Column(String(200), nullable=False, index=True)
    descricao = Column(Text)
    tipo_servico = Column(Enum(TipoServico), nullable=False)
    status = Column(Enum(StatusObra), default=StatusObra.ORCAMENTO, nullable=False, index=True)
    
    # Cliente e localização
    cliente_nome = Column(String(200), nullable=False, index=True)
    cliente_telefone = Column(String(20))
    cliente_email = Column(String(100))
    endereco_completo = Column(Text, nullable=False)
    cidade = Column(String(100), nullable=False)
    
    # Valores
    valor_orcado = Column(Numeric(10, 2))
    valor_real = Column(Numeric(10, 2), default=0)
    valor_mao_obra = Column(Numeric(10, 2))
    valor_materiais = Column(Numeric(10, 2))
    
    # Datas
    data_orcamento = Column(DateTime(timezone=True), nullable=False, index=True)
    data_inicio_prevista = Column(DateTime(timezone=True))
    data_inicio_real = Column(DateTime(timezone=True))
    data_fim_prevista = Column(DateTime(timezone=True))
    data_fim_real = Column(DateTime(timezone=True))
    
    # Controle
    prioridade = Column(String(10), default="media")  # baixa, media, alta, urgente
    observacoes = Column(Text)
    garantia_meses = Column(Integer, default=12)
    
    # Responsável
    tecnico_responsavel = Column(String(100))
    equipe = Column(Text)  # JSON com lista de técnicos
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relacionamentos
    equipamentos = relationship("EquipamentoObra", back_populates="obra")
    fotos = relationship("FotoObra", back_populates="obra")
    despesas = relationship("DespesaObra", back_populates="obra")

    def __repr__(self):
        return f"<Obra(id={self.id}, titulo='{self.titulo}', status='{self.status}')>"

class EquipamentoObra(Base):
    __tablename__ = "equipamentos_obra"

    id = Column(Integer, primary_key=True, index=True)
    obra_id = Column(Integer, ForeignKey("obras.id"), nullable=False)
    
    # Equipamento
    nome = Column(String(200), nullable=False)
    marca = Column(String(100))
    modelo = Column(String(100))
    potencia = Column(String(50))  # Ex: 12000 BTU
    quantidade = Column(Integer, default=1)
    valor_unitario = Column(Numeric(10, 2))
    valor_total = Column(Numeric(10, 2))
    
    # Status
    status = Column(String(50), default="planejado")  # planejado, comprado, instalado
    observacoes = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relacionamento
    obra = relationship("Obra", back_populates="equipamentos")

class FotoObra(Base):
    __tablename__ = "fotos_obra"

    id = Column(Integer, primary_key=True, index=True)
    obra_id = Column(Integer, ForeignKey("obras.id"), nullable=False)
    
    # Foto
    titulo = Column(String(200))
    descricao = Column(Text)
    arquivo_nome = Column(String(255), nullable=False)
    arquivo_path = Column(String(500), nullable=False)
    tipo_foto = Column(String(50))  # antes, durante, depois, problema
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relacionamento
    obra = relationship("Obra", back_populates="fotos")

class DespesaObra(Base):
    __tablename__ = "despesas_obra"

    id = Column(Integer, primary_key=True, index=True)
    obra_id = Column(Integer, ForeignKey("obras.id"), nullable=False)
    
    # Despesa específica da obra
    descricao = Column(String(200), nullable=False)
    categoria = Column(String(100))  # material, combustivel, alimentacao, etc
    valor = Column(Numeric(10, 2), nullable=False)
    data_despesa = Column(DateTime(timezone=True), nullable=False)
    
    # Comprovante
    nota_fiscal = Column(String(100))
    comprovante_path = Column(String(500))
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relacionamento
    obra = relationship("Obra", back_populates="despesas")