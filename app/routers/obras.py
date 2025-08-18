from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import and_, extract, func, or_
from typing import List, Optional
from datetime import datetime, date, timedelta
from ..database import get_db
from ..models.obra import Obra, EquipamentoObra, FotoObra, DespesaObra, StatusObra, TipoServico
from ..schemas.obra import (
    ObraCreate, ObraUpdate, ObraResponse, ObraStats, DashboardObras,
    EquipamentoObraCreate, EquipamentoObraResponse,
    FotoObraCreate, FotoObraResponse,
    DespesaObraCreate, DespesaObraResponse
)
from ..auth_secure import get_current_user
from ..security import security_manager, limiter

router = APIRouter(
    prefix="/obras",
    tags=["🏗️ Obras em Andamento"],
    responses={404: {"description": "Obra não encontrada"}}
)

@router.post("/", response_model=ObraResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
async def create_obra(
    request: Request,
    obra: ObraCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """🏗️ Criar Nova Obra"""
    
    # Sanitizar dados
    obra_data = obra.dict()
    obra_data['titulo'] = security_manager.sanitize_input(obra_data['titulo'])
    obra_data['cliente_nome'] = security_manager.sanitize_input(obra_data['cliente_nome'])
    obra_data['endereco_completo'] = security_manager.sanitize_input(obra_data['endereco_completo'])
    
    db_obra = Obra(**obra_data)
    db.add(db_obra)
    db.commit()
    db.refresh(db_obra)
    
    # Log de auditoria
    security_manager.log_security_event(
        "OBRA_CREATED",
        current_user['email'],
        request.client.host,
        {
            "obra_id": db_obra.id,
            "titulo": obra_data['titulo'][:50],
            "cliente": obra_data['cliente_nome'][:50],
            "tipo_servico": obra_data['tipo_servico']
        }
    )
    
    return db_obra

@router.get("/", response_model=List[ObraResponse])
@limiter.limit("100/minute")
async def list_obras(
    request: Request,
    skip: int = 0,
    limit: int = Query(50, le=200),
    status_obra: Optional[str] = None,
    tipo_servico: Optional[str] = None,
    cidade: Optional[str] = None,
    tecnico: Optional[str] = None,
    prioridade: Optional[str] = None,
    mes: Optional[int] = Query(None, ge=1, le=12),
    ano: Optional[int] = Query(None, ge=2020),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """📋 Listar Obras com Filtros"""
    
    query = db.query(Obra)
    
    # Aplicar filtros
    if status_obra:
        query = query.filter(Obra.status == status_obra)
    
    if tipo_servico:
        query = query.filter(Obra.tipo_servico == tipo_servico)
    
    if cidade:
        query = query.filter(Obra.cidade.ilike(f"%{cidade}%"))
    
    if tecnico:
        query = query.filter(Obra.tecnico_responsavel.ilike(f"%{tecnico}%"))
    
    if prioridade:
        query = query.filter(Obra.prioridade == prioridade)
    
    if mes and ano:
        query = query.filter(
            and_(
                extract('month', Obra.data_orcamento) == mes,
                extract('year', Obra.data_orcamento) == ano
            )
        )
    elif ano:
        query = query.filter(extract('year', Obra.data_orcamento) == ano)
    
    # Ordenar por prioridade e data
    prioridade_order = {
        'urgente': 1,
        'alta': 2,
        'media': 3,
        'baixa': 4
    }
    
    obras = query.order_by(
        Obra.status,
        Obra.data_inicio_prevista
    ).offset(skip).limit(limit).all()
    
    return obras

@router.get("/dashboard", response_model=DashboardObras)
@limiter.limit("30/minute")
async def get_dashboard_obras(
    request: Request,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """📊 Dashboard de Obras"""
    
    hoje = datetime.now().date()
    inicio_mes = hoje.replace(day=1)
    
    # Obras urgentes (alta prioridade ou atrasadas)
    obras_urgentes = db.query(Obra).filter(
        or_(
            Obra.prioridade == "urgente",
            and_(
                Obra.data_fim_prevista < datetime.now(),
                Obra.status.in_(["aprovada", "em_andamento"])
            )
        )
    ).limit(5).all()
    
    # Obras atrasadas
    obras_atrasadas = db.query(Obra).filter(
        and_(
            Obra.data_fim_prevista < datetime.now(),
            Obra.status.in_(["aprovada", "em_andamento"])
        )
    ).limit(10).all()
    
    # Obras finalizadas no mês
    obras_finalizadas_mes = db.query(func.count(Obra.id)).filter(
        and_(
            Obra.status == "finalizada",
            Obra.data_fim_real >= inicio_mes
        )
    ).scalar()
    
    # Faturamento do mês
    faturamento_mes = db.query(func.coalesce(func.sum(Obra.valor_real), 0)).filter(
        and_(
            Obra.status == "finalizada",
            Obra.data_fim_real >= inicio_mes
        )
    ).scalar()
    
    # Obras por status
    obras_por_status = {}
    for status_enum in StatusObra:
        count = db.query(func.count(Obra.id)).filter(Obra.status == status_enum.value).scalar()
        obras_por_status[status_enum.value] = count
    
    # Obras por tipo
    obras_por_tipo = {}
    for tipo_enum in TipoServico:
        count = db.query(func.count(Obra.id)).filter(Obra.tipo_servico == tipo_enum.value).scalar()
        obras_por_tipo[tipo_enum.value] = count
    
    return DashboardObras(
        obras_urgentes=obras_urgentes,
        obras_atrasadas=obras_atrasadas,
        obras_finalizadas_mes=obras_finalizadas_mes or 0,
        faturamento_mes=faturamento_mes or 0,
        obras_por_status=obras_por_status,
        obras_por_tipo=obras_por_tipo
    )

@router.get("/stats", response_model=ObraStats)
@limiter.limit("50/minute")
async def get_obras_stats(
    request: Request,
    mes: Optional[int] = Query(None, ge=1, le=12),
    ano: Optional[int] = Query(None, ge=2020),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """📈 Estatísticas das Obras"""
    
    query = db.query(Obra)
    
    if mes and ano:
        query = query.filter(
            and_(
                extract('month', Obra.data_orcamento) == mes,
                extract('year', Obra.data_orcamento) == ano
            )
        )
    elif ano:
        query = query.filter(extract('year', Obra.data_orcamento) == ano)
    
    # Estatísticas básicas
    total_obras = query.count()
    obras_orcamento = query.filter(Obra.status == "orcamento").count()
    obras_andamento = query.filter(Obra.status == "em_andamento").count()
    obras_finalizadas = query.filter(Obra.status == "finalizada").count()
    
    # Valores
    valor_total_orcado = query.with_entities(
        func.coalesce(func.sum(Obra.valor_orcado), 0)
    ).scalar()
    
    valor_total_realizado = query.filter(Obra.status == "finalizada").with_entities(
        func.coalesce(func.sum(Obra.valor_real), 0)
    ).scalar()
    
    # Prazo médio (obras finalizadas)
    obras_finalizadas_com_prazo = query.filter(
        and_(
            Obra.status == "finalizada",
            Obra.data_inicio_real.isnot(None),
            Obra.data_fim_real.isnot(None)
        )
    ).all()
    
    prazo_medio = None
    if obras_finalizadas_com_prazo:
        total_dias = sum([
            (obra.data_fim_real - obra.data_inicio_real).days 
            for obra in obras_finalizadas_com_prazo
        ])
        prazo_medio = total_dias / len(obras_finalizadas_com_prazo)
    
    return ObraStats(
        total_obras=total_obras,
        obras_orcamento=obras_orcamento,
        obras_andamento=obras_andamento,
        obras_finalizadas=obras_finalizadas,
        valor_total_orcado=valor_total_orcado,
        valor_total_realizado=valor_total_realizado,
        prazo_medio_conclusao=prazo_medio
    )

@router.get("/{obra_id}", response_model=ObraResponse)
@limiter.limit("60/minute")
async def get_obra(
    request: Request,
    obra_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """🔍 Obter Obra por ID"""
    
    obra = db.query(Obra).filter(Obra.id == obra_id).first()
    if not obra:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Obra não encontrada"
        )
    return obra

@router.put("/{obra_id}", response_model=ObraResponse)
@limiter.limit("30/minute")
async def update_obra(
    request: Request,
    obra_id: int,
    obra_update: ObraUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """✏️ Atualizar Obra"""
    
    db_obra = db.query(Obra).filter(Obra.id == obra_id).first()
    if not db_obra:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Obra não encontrada"
        )
    
    # Armazenar valores antigos para log
    old_status = db_obra.status
    
    # Aplicar atualizações
    update_data = {}
    for field, value in obra_update.dict(exclude_unset=True).items():
        if field in ["titulo", "cliente_nome", "endereco_completo"] and value:
            update_data[field] = security_manager.sanitize_input(str(value))
        else:
            update_data[field] = value
    
    for field, value in update_data.items():
        setattr(db_obra, field, value)
    
    # Auto-preencher datas baseadas no status
    if obra_update.status and obra_update.status != old_status:
        if obra_update.status == "em_andamento" and not db_obra.data_inicio_real:
            db_obra.data_inicio_real = datetime.now()
        elif obra_update.status == "finalizada" and not db_obra.data_fim_real:
            db_obra.data_fim_real = datetime.now()
    
    db.commit()
    db.refresh(db_obra)
    
    # Log de auditoria
    security_manager.log_security_event(
        "OBRA_UPDATED",
        current_user['email'],
        request.client.host,
        {
            "obra_id": obra_id,
            "updated_fields": list(update_data.keys()),
            "old_status": old_status.value if old_status else None,
            "new_status": db_obra.status.value if db_obra.status else None
        }
    )
    
    return db_obra

# Equipamentos da obra
@router.post("/{obra_id}/equipamentos", response_model=EquipamentoObraResponse)
@limiter.limit("20/minute")
async def add_equipamento_obra(
    request: Request,
    obra_id: int,
    equipamento: EquipamentoObraCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """🔧 Adicionar Equipamento à Obra"""
    
    # Verificar se obra existe
    obra = db.query(Obra).filter(Obra.id == obra_id).first()
    if not obra:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Obra não encontrada"
        )
    
    equipamento_data = equipamento.dict()
    equipamento_data['obra_id'] = obra_id
    equipamento_data['nome'] = security_manager.sanitize_input(equipamento_data['nome'])
    
    db_equipamento = EquipamentoObra(**equipamento_data)
    db.add(db_equipamento)
    db.commit()
    db.refresh(db_equipamento)
    
    return db_equipamento

# Despesas da obra
@router.post("/{obra_id}/despesas", response_model=DespesaObraResponse)
@limiter.limit("20/minute")
async def add_despesa_obra(
    request: Request,
    obra_id: int,
    despesa: DespesaObraCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """💰 Adicionar Despesa à Obra"""
    
    # Verificar se obra existe
    obra = db.query(Obra).filter(Obra.id == obra_id).first()
    if not obra:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Obra não encontrada"
        )
    
    despesa_data = despesa.dict()
    despesa_data['obra_id'] = obra_id
    despesa_data['descricao'] = security_manager.sanitize_input(despesa_data['descricao'])
    
    db_despesa = DespesaObra(**despesa_data)
    db.add(db_despesa)
    
    # Atualizar valor real da obra
    total_despesas = db.query(func.sum(DespesaObra.valor)).filter(
        DespesaObra.obra_id == obra_id
    ).scalar() or 0
    total_despesas += float(despesa.valor)
    
    obra.valor_real = total_despesas
    
    db.commit()
    db.refresh(db_despesa)
    
    return db_despesa