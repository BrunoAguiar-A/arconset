# ===============================
# 📁 routers/reports.py - ARQUIVO COMPLETO
# ===============================

from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import and_, extract, func, or_
from typing import Optional
from datetime import datetime, date, timedelta
from decimal import Decimal
import io
from ..database import get_db

from ..models.expense import Expense
from ..models.category import Category
from ..auth_secure import get_current_user
from ..security import security_manager, limiter
from app.utils.relatorios_pdf import RelatoriosPDF

router = APIRouter(
    prefix="/reports",
    tags=["📄 Relatórios PDF"],
    responses={404: {"description": "Dados não encontrados"}}
)

# Instanciar classe de relatórios
relatorios = RelatoriosPDF()


# ===============================
# 💰 RELATÓRIOS FINANCEIROS
# ===============================

@router.get("/financeiro/consolidado")
@limiter.limit("5/minute")  # Mais restritivo - relatório sensível
async def relatorio_financeiro_consolidado(
    request: Request,
    data_inicio: date = Query(..., description="Data início (YYYY-MM-DD)"),
    data_fim: date = Query(..., description="Data fim (YYYY-MM-DD)"),
    incluir_obras: bool = True,
    incluir_despesas_gerais: bool = True,
    categoria_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """💼 Relatório Financeiro Consolidado"""
    
    try:
        # Converter para datetime
        dt_inicio = datetime.combine(data_inicio, datetime.min.time())
        dt_fim = datetime.combine(data_fim, datetime.max.time())
        
        pdf_buffer = relatorios.gerar_relatorio_financeiro_consolidado(
            dt_inicio, dt_fim, incluir_obras, incluir_despesas_gerais, categoria_id, db
        )
        
        # Log de auditoria para relatório sensível
        security_manager.log_security_event(
            "REPORT_FINANCEIRO_CONSOLIDADO_GENERATED",
            current_user['email'],
            request.client.host,
            {
                "data_inicio": data_inicio.isoformat(),
                "data_fim": data_fim.isoformat(),
                "incluir_obras": incluir_obras,
                "incluir_despesas_gerais": incluir_despesas_gerais,
                "categoria_id": categoria_id,
                "WARNING": "RELATORIO_FINANCEIRO_SENSIVEL"
            }
        )
        
        filename = f"financeiro_consolidado_{data_inicio.strftime('%Y%m%d')}_{data_fim.strftime('%Y%m%d')}.pdf"
        
        return StreamingResponse(
            io.BytesIO(pdf_buffer.read()),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao gerar relatório: {str(e)}"
        )

@router.get("/despesas/periodo")
@limiter.limit("10/minute")
async def relatorio_despesas_periodo(
    request: Request,
    data_inicio: date = Query(..., description="Data início (YYYY-MM-DD)"),
    data_fim: date = Query(..., description="Data fim (YYYY-MM-DD)"),
    categoria_id: Optional[int] = None,
    apenas_pagas: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """💸 Relatório de Despesas por Período"""
    
    try:
        # Converter para datetime
        dt_inicio = datetime.combine(data_inicio, datetime.min.time())
        dt_fim = datetime.combine(data_fim, datetime.max.time())
        
        pdf_buffer = relatorios.gerar_relatorio_despesas_periodo(
            dt_inicio, dt_fim, categoria_id, apenas_pagas, db
        )
        
        # Log de auditoria
        security_manager.log_security_event(
            "REPORT_DESPESAS_PERIODO_GENERATED",
            current_user['email'],
            request.client.host,
            {
                "data_inicio": data_inicio.isoformat(),
                "data_fim": data_fim.isoformat(),
                "categoria_id": categoria_id,
                "apenas_pagas": apenas_pagas
            }
        )
        
        filename = f"despesas_{data_inicio.strftime('%Y%m%d')}_{data_fim.strftime('%Y%m%d')}.pdf"
        
        return StreamingResponse(
            io.BytesIO(pdf_buffer.read()),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao gerar relatório: {str(e)}"
        )

@router.get("/categorias/analise")
@limiter.limit("15/minute")
async def relatorio_analise_categorias(
    request: Request,
    data_inicio: date = Query(..., description="Data início (YYYY-MM-DD)"),
    data_fim: date = Query(..., description="Data fim (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """📊 Relatório de Análise por Categorias"""
    
    try:
        # Converter para datetime
        dt_inicio = datetime.combine(data_inicio, datetime.min.time())
        dt_fim = datetime.combine(data_fim, datetime.max.time())
        
        pdf_buffer = relatorios.gerar_relatorio_analise_categorias(dt_inicio, dt_fim, db)
        
        # Log de auditoria
        security_manager.log_security_event(
            "REPORT_CATEGORIAS_ANALISE_GENERATED",
            current_user['email'],
            request.client.host,
            {
                "data_inicio": data_inicio.isoformat(),
                "data_fim": data_fim.isoformat(),
                "report_type": "analise_categorias"
            }
        )
        
        filename = f"analise_categorias_{data_inicio.strftime('%Y%m%d')}_{data_fim.strftime('%Y%m%d')}.pdf"
        
        return StreamingResponse(
            io.BytesIO(pdf_buffer.read()),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao gerar relatório: {str(e)}"
        )

# ===============================
# 📊 RELATÓRIOS DASHBOARD
# ===============================

@router.get("/dashboard/mensal")
@limiter.limit("10/minute")
async def relatorio_dashboard_mensal(
    request: Request,
    mes: int = Query(..., ge=1, le=12),
    ano: int = Query(..., ge=2020),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """📈 Relatório Dashboard Mensal"""
    
    try:
        pdf_buffer = relatorios.gerar_relatorio_dashboard_mensal(mes, ano, db)
        
        # Log de auditoria
        security_manager.log_security_event(
            "REPORT_DASHBOARD_MENSAL_GENERATED",
            current_user['email'],
            request.client.host,
            {
                "mes": mes,
                "ano": ano,
                "report_type": "dashboard_mensal"
            }
        )
        
        filename = f"dashboard_{ano}_{mes:02d}.pdf"
        
        return StreamingResponse(
            io.BytesIO(pdf_buffer.read()),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao gerar relatório: {str(e)}"
        )

@router.get("/executivo/trimestral")
@limiter.limit("3/minute")  # Muito restritivo - relatório executivo
async def relatorio_executivo_trimestral(
    request: Request,
    trimestre: int = Query(..., ge=1, le=4),
    ano: int = Query(..., ge=2020),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """👔 Relatório Executivo Trimestral"""
    
    try:
        pdf_buffer = relatorios.gerar_relatorio_executivo_trimestral(trimestre, ano, db)
        
        # Log de auditoria CRÍTICA para relatório executivo
        security_manager.log_security_event(
            "REPORT_EXECUTIVO_GENERATED",
            current_user['email'],
            request.client.host,
            {
                "trimestre": trimestre,
                "ano": ano,
                "report_type": "executivo_trimestral",
                "CRITICAL": "RELATORIO_EXECUTIVO_GERADO"
            }
        )
        
        filename = f"executivo_Q{trimestre}_{ano}.pdf"
        
        return StreamingResponse(
            io.BytesIO(pdf_buffer.read()),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao gerar relatório: {str(e)}"
        )