from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import and_, extract, func
from typing import Optional
from datetime import date, datetime
import pandas as pd
import io
from ..database import get_db
from ..models.expense import Expense
from ..models.category import Category

router = APIRouter(
    prefix="/reports",
    tags=["Relatórios"]
)

@router.get("/monthly-summary")
def monthly_summary(
    year: int = Query(..., ge=2020),
    category_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Resumo mensal de gastos por categoria"""
    query = db.query(
        extract('month', Expense.expense_date).label('month'),
        Category.name.label('category_name'),
        func.sum(Expense.amount).label('total_amount'),
        func.count(Expense.id).label('count')
    ).join(Category).filter(
        extract('year', Expense.expense_date) == year
    )
    
    if category_id:
        query = query.filter(Expense.category_id == category_id)
    
    results = query.group_by(
        extract('month', Expense.expense_date),
        Category.name
    ).order_by('month', 'category_name').all()
    
    # Organizar dados por mês
    monthly_data = {}
    months = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
              'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']
    
    for result in results:
        month_name = months[int(result.month) - 1]
        if month_name not in monthly_data:
            monthly_data[month_name] = {}
        
        monthly_data[month_name][result.category_name] = {
            'total_amount': float(result.total_amount),
            'count': result.count
        }
    
    return {
        'year': year,
        'monthly_summary': monthly_data
    }

@router.get("/category-breakdown")
def category_breakdown(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    month: Optional[int] = Query(None, ge=1, le=12),
    year: Optional[int] = Query(None, ge=2020),
    db: Session = Depends(get_db)
):
    """Breakdown de gastos por categoria"""
    query = db.query(
        Category.name.label('category_name'),
        Category.color.label('category_color'),
        func.sum(Expense.amount).label('total_amount'),
        func.count(Expense.id).label('count'),
        func.avg(Expense.amount).label('avg_amount')
    ).join(Category)
    
    # Aplicar filtros de data
    if month and year:
        query = query.filter(
            and_(
                extract('month', Expense.expense_date) == month,
                extract('year', Expense.expense_date) == year
            )
        )
    elif year:
        query = query.filter(extract('year', Expense.expense_date) == year)
    
    if start_date:
        query = query.filter(Expense.expense_date >= start_date)
    
    if end_date:
        query = query.filter(Expense.expense_date <= end_date)
    
    results = query.group_by(
        Category.name, Category.color
    ).order_by(func.sum(Expense.amount).desc()).all()
    
    total_amount = sum(float(result.total_amount) for result in results)
    
    breakdown = []
    for result in results:
        amount = float(result.total_amount)
        percentage = (amount / total_amount * 100) if total_amount > 0 else 0
        
        breakdown.append({
            'category_name': result.category_name,
            'category_color': result.category_color,
            'total_amount': amount,
            'count': result.count,
            'avg_amount': float(result.avg_amount),
            'percentage': round(percentage, 2)
        })
    
    return {
        'total_amount': total_amount,
        'categories': breakdown
    }

@router.get("/expenses-trend")
def expenses_trend(
    period: str = Query("monthly", regex="^(daily|weekly|monthly)$"),
    year: Optional[int] = Query(None, ge=2020),
    category_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Tendência de gastos ao longo do tempo"""
    if period == "monthly":
        date_part = extract('month', Expense.expense_date)
        date_label = "month"
    elif period == "weekly":
        date_part = extract('week', Expense.expense_date)
        date_label = "week"
    else:  # daily
        date_part = extract('day', Expense.expense_date)
        date_label = "day"
    
    query = db.query(
        date_part.label(date_label),
        func.sum(Expense.amount).label('total_amount'),
        func.count(Expense.id).label('count')
    )
    
    if year:
        query = query.filter(extract('year', Expense.expense_date) == year)
    
    if category_id:
        query = query.filter(Expense.category_id == category_id)
    
    results = query.group_by(date_part).order_by(date_part).all()
    
    trend_data = []
    for result in results:
        trend_data.append({
            date_label: getattr(result, date_label),
            'total_amount': float(result.total_amount),
            'count': result.count
        })
    
    return {
        'period': period,
        'year': year,
        'trend': trend_data
    }

@router.get("/export/excel")
def export_to_excel(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    category_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Exportar relatório para Excel"""
    query = db.query(
        Expense.id,
        Expense.title,
        Expense.description,
        Expense.amount,
        Expense.expense_date,
        Expense.due_date,
        Expense.is_paid,
        Expense.payment_date,
        Expense.payment_method,
        Expense.supplier,
        Expense.invoice_number,
        Category.name.label('category_name')
    ).join(Category)
    
    # Aplicar filtros
    if start_date:
        query = query.filter(Expense.expense_date >= start_date)
    
    if end_date:
        query = query.filter(Expense.expense_date <= end_date)
    
    if category_id:
        query = query.filter(Expense.category_id == category_id)
    
    expenses = query.order_by(Expense.expense_date.desc()).all()
    
    # Converter para DataFrame
    df = pd.DataFrame([{
        'ID': exp.id,
        'Título': exp.title,
        'Descrição': exp.description,
        'Valor': float(exp.amount),
        'Data da Despesa': exp.expense_date,
        'Data de Vencimento': exp.due_date,
        'Pago': 'Sim' if exp.is_paid else 'Não',
        'Data do Pagamento': exp.payment_date,
        'Método de Pagamento': exp.payment_method,
        'Fornecedor': exp.supplier,
        'Número da Fatura': exp.invoice_number,
        'Categoria': exp.category_name
    } for exp in expenses])
    
    # Criar arquivo Excel em memória
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Despesas', index=False)
        
        # Adicionar resumo por categoria
        summary = df.groupby('Categoria').agg({
            'Valor': ['sum', 'count', 'mean']
        }).round(2)
        summary.columns = ['Total', 'Quantidade', 'Média']
        summary.to_excel(writer, sheet_name='Resumo por Categoria')
    
    output.seek(0)
    
    filename = f"relatorio_despesas_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    return StreamingResponse(
        io.BytesIO(output.read()),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/payment-status")
def payment_status_report(
    month: Optional[int] = Query(None, ge=1, le=12),
    year: Optional[int] = Query(None, ge=2020),
    db: Session = Depends(get_db)
):
    """Relatório de status de pagamentos"""
    query = db.query(Expense)
    
    if month and year:
        query = query.filter(
            and_(
                extract('month', Expense.expense_date) == month,
                extract('year', Expense.expense_date) == year
            )
        )
    elif year:
        query = query.filter(extract('year', Expense.expense_date) == year)
    
    # Despesas vencidas não pagas
    overdue = query.filter(
        and_(
            Expense.is_paid == False,
            Expense.due_date < datetime.now()
        )
    ).all()
    
    # Despesas a vencer (próximos 30 dias)
    upcoming = query.filter(
        and_(
            Expense.is_paid == False,
            Expense.due_date >= datetime.now(),
            Expense.due_date <= datetime.now().date()
        )
    ).all()
    
    # Despesas pagas
    paid = query.filter(Expense.is_paid == True).all()
    
    return {
        'overdue': {
            'count': len(overdue),
            'total_amount': sum(float(exp.amount) for exp in overdue),
            'expenses': [{'id': exp.id, 'title': exp.title, 'amount': float(exp.amount), 'due_date': exp.due_date} for exp in overdue]
        },
        'upcoming': {
            'count': len(upcoming),
            'total_amount': sum(float(exp.amount) for exp in upcoming),
            'expenses': [{'id': exp.id, 'title': exp.title, 'amount': float(exp.amount), 'due_date': exp.due_date} for exp in upcoming]
        },
        'paid': {
            'count': len(paid),
            'total_amount': sum(float(exp.amount) for exp in paid)
        }
    }