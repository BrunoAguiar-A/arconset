from pydantic import BaseModel, validator
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from enum import Enum

class StatusObra(str, Enum):
    ORCAMENTO = "orcamento"
    APROVADA = "aprovada"
    EM_ANDAMENTO = "em_andamento"
    PAUSADA = "pausada"
    FINALIZADA = "finalizada"
    CANCELADA = "cancelada"

class TipoServico(str, Enum):
    INSTALACAO = "instalacao"
    MANUTENCAO = "manutencao"
    REPARO = "reparo"
    LIMPEZA = "limpeza"
    TROCA_EQUIPAMENTO = "troca_equipamento"

class Prioridade(str, Enum):
    BAIXA = "baixa"
    MEDIA = "media"
    ALTA = "alta"
    URGENTE = "urgente"

# Esquemas base
class ObraBase(BaseModel):
    titulo: str
    descricao: Optional[str] = None
    tipo_servico: TipoServico
    cliente_nome: str
    cliente_telefone: Optional[str] = None
    cliente_email: Optional[str] = None
    endereco_completo: str
    cidade: str
    valor_orcado: Optional[Decimal] = None
    valor_mao_obra: Optional[Decimal] = None
    valor_materiais: Optional[Decimal] = None
    data_orcamento: datetime
    data_inicio_prevista: Optional[datetime] = None
    data_fim_prevista: Optional[datetime] = None
    prioridade: Optional[str] = "media"
    tecnico_responsavel: Optional[str] = None
    equipe: Optional[str] = None
    observacoes: Optional[str] = None
    garantia_meses: Optional[int] = 12

    @validator('valor_orcado', 'valor_mao_obra', 'valor_materiais')
    def validate_valores(cls, v):
        if v is not None and v < 0:
            raise ValueError('Valores devem ser positivos')
        return v

class ObraCreate(ObraBase):
    pass

class ObraUpdate(BaseModel):
    titulo: Optional[str] = None
    descricao: Optional[str] = None
    tipo_servico: Optional[TipoServico] = None
    status: Optional[StatusObra] = None
    cliente_nome: Optional[str] = None
    cliente_telefone: Optional[str] = None
    cliente_email: Optional[str] = None
    endereco_completo: Optional[str] = None
    cidade: Optional[str] = None
    valor_orcado: Optional[Decimal] = None
    valor_real: Optional[Decimal] = None
    valor_mao_obra: Optional[Decimal] = None
    valor_materiais: Optional[Decimal] = None
    data_inicio_prevista: Optional[datetime] = None
    data_inicio_real: Optional[datetime] = None
    data_fim_prevista: Optional[datetime] = None
    data_fim_real: Optional[datetime] = None
    prioridade: Optional[str] = None
    tecnico_responsavel: Optional[str] = None
    equipe: Optional[str] = None
    observacoes: Optional[str] = None
    garantia_meses: Optional[int] = None

# Equipamentos
class EquipamentoObraBase(BaseModel):
    nome: str
    marca: Optional[str] = None
    modelo: Optional[str] = None
    potencia: Optional[str] = None
    quantidade: int = 1
    valor_unitario: Optional[Decimal] = None
    valor_total: Optional[Decimal] = None
    status: Optional[str] = "planejado"
    observacoes: Optional[str] = None

class EquipamentoObraCreate(EquipamentoObraBase):
    obra_id: int

class EquipamentoObraResponse(EquipamentoObraBase):
    id: int
    obra_id: int
    created_at: datetime

    class Config:
        from_attributes = True

# Fotos
class FotoObraBase(BaseModel):
    titulo: Optional[str] = None
    descricao: Optional[str] = None
    tipo_foto: Optional[str] = None

class FotoObraCreate(FotoObraBase):
    obra_id: int
    arquivo_nome: str
    arquivo_path: str

class FotoObraResponse(FotoObraBase):
    id: int
    obra_id: int
    arquivo_nome: str
    arquivo_path: str
    created_at: datetime

    class Config:
        from_attributes = True

# Despesas da obra
class DespesaObraBase(BaseModel):
    descricao: str
    categoria: Optional[str] = None
    valor: Decimal
    data_despesa: datetime
    nota_fiscal: Optional[str] = None

class DespesaObraCreate(DespesaObraBase):
    obra_id: int

class DespesaObraResponse(DespesaObraBase):
    id: int
    obra_id: int
    created_at: datetime

    class Config:
        from_attributes = True

# Obra completa
class ObraResponse(ObraBase):
    id: int
    status: StatusObra
    valor_real: Optional[Decimal]
    data_inicio_real: Optional[datetime]
    data_fim_real: Optional[datetime]
    created_at: datetime
    updated_at: Optional[datetime]
    
    # Relacionamentos
    equipamentos: List[EquipamentoObraResponse] = []
    fotos: List[FotoObraResponse] = []
    despesas: List[DespesaObraResponse] = []

    class Config:
        from_attributes = True

# Estatísticas
class ObraStats(BaseModel):
    total_obras: int
    obras_orcamento: int
    obras_andamento: int
    obras_finalizadas: int
    valor_total_orcado: Decimal
    valor_total_realizado: Decimal
    prazo_medio_conclusao: Optional[float]

# Dashboard
class DashboardObras(BaseModel):
    obras_urgentes: List[ObraResponse]
    obras_atrasadas: List[ObraResponse]
    obras_finalizadas_mes: int
    faturamento_mes: Decimal
    obras_por_status: dict
    obras_por_tipo: dict