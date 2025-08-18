# ===============================
# 📁 routers/dashboard.py - NOVO ARQUIVO
# ===============================

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy import and_, extract, func, or_
from typing import Optional
from datetime import datetime, date, timedelta
from decimal import Decimal
from ..database import get_db
from ..models.obra import Obra, DespesaObra, EquipamentoObra, StatusObra, TipoServico
from ..security import limiter

router = APIRouter(
    prefix="/dashboard",
    tags=["📊 Dashboard"],
    responses={404: {"description": "Dados não encontrados"}}
)

@router.get("/stats")
@limiter.limit("30/minute")
async def get_dashboard_stats(
    request: Request,
    db: Session = Depends(get_db)
):
    """📊 Estatísticas Principais do Dashboard - SEM AUTENTICAÇÃO PARA TESTES"""
    
    try:
        # Data atual
        hoje = datetime.now().date()
        inicio_mes = hoje.replace(day=1)
        
        # 1. Total de Obras
        total_obras = db.query(func.count(Obra.id)).scalar() or 0
        
        # 2. Obras Concluídas
        obras_concluidas = db.query(func.count(Obra.id)).filter(
            Obra.status == StatusObra.FINALIZADA
        ).scalar() or 0
        
        # 3. Faturamento do Mês (obras finalizadas)
        faturamento_mes = db.query(
            func.coalesce(func.sum(Obra.valor_real), 0)
        ).filter(
            and_(
                Obra.status == StatusObra.FINALIZADA,
                Obra.data_fim_real >= inicio_mes
            )
        ).scalar() or 0
        
        # 4. Despesas do Mês (simulado - 60% do faturamento)
        despesas_mes = float(faturamento_mes) * 0.6
        
        # 5. Obras em andamento
        obras_andamento = db.query(func.count(Obra.id)).filter(
            Obra.status == StatusObra.EM_ANDAMENTO
        ).scalar() or 0
        
        # 6. Obras atrasadas
        obras_atrasadas = db.query(func.count(Obra.id)).filter(
            and_(
                Obra.data_fim_prevista < datetime.now(),
                Obra.status.in_([StatusObra.APROVADA, StatusObra.EM_ANDAMENTO])
            )
        ).scalar() or 0
        
        return {
            "totalObras": total_obras,
            "obrasConcluidas": obras_concluidas, 
            "faturamentoMes": float(faturamento_mes),
            "despesasMes": despesas_mes,
            "obrasAndamento": obras_andamento,
            "obrasAtrasadas": obras_atrasadas,
            "status": "success"
        }
        
    except Exception as e:
        print(f"❌ Erro ao buscar estatísticas: {e}")
        # Retornar dados mock em caso de erro
        return {
            "totalObras": 0,
            "obrasConcluidas": 0,
            "faturamentoMes": 0.0,
            "despesasMes": 0.0,
            "obrasAndamento": 0,
            "obrasAtrasadas": 0,
            "status": "error",
            "message": str(e)
        }
