from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import and_, extract, func
from typing import List, Optional
from datetime import datetime, date
from ..database import get_db
from ..models.expense import Expense
from ..models.category import Category
from ..schemas.expense import ExpenseCreate, ExpenseUpdate, ExpenseResponse, ExpenseStats
from ..auth_secure import get_current_user, api_rate_limit, sensitive_rate_limit
from ..security import security_manager, validate_financial_data, limiter

router = APIRouter(
    prefix="/expenses",
    tags=["💰 Despesas Protegidas"],
    responses={404: {"description": "Despesa não encontrada"}}
)

@router.post("/", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")  # Máximo 20 criações por minuto
async def create_expense(
    request: Request,
    expense: ExpenseCreate, 
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    💰 Criar Nova Despesa (PROTEGIDO)
    
    Validações de segurança:
    - Autenticação obrigatória
    - Rate limiting (20/min)
    - Sanitização de dados
    - Logs de auditoria
    - Validação de valores
    """
    
    # Validar e sanitizar dados financeiros
    validated_amount, clean_title = validate_financial_data(
        float(expense.amount), 
        expense.title
    )
    
    # Sanitizar outros campos
    clean_description = security_manager.sanitize_input(expense.description or "")
    clean_supplier = security_manager.sanitize_input(expense.supplier or "")
    clean_invoice = security_manager.sanitize_input(expense.invoice_number or "")
    
    # Verificar se categoria existe
    category = db.query(Category).filter(Category.id == expense.category_id).first()
    if not category:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Categoria não encontrada"
        )
    
    # Criar despesa com dados sanitizados
    expense_data = expense.dict()
    expense_data.update({
        'title': clean_title,
        'description': clean_description,
        'supplier': clean_supplier,
        'invoice_number': clean_invoice,
        'amount': validated_amount
    })
    
    db_expense = Expense(**expense_data)
    db.add(db_expense)
    db.commit()
    db.refresh(db_expense)
    
    # Log de auditoria
    security_manager.log_security_event(
        "EXPENSE_CREATED",
        current_user['email'],
        request.client.host,
        {
            "expense_id": db_expense.id,
            "amount": float(validated_amount),
            "category_id": expense.category_id,
            "title": clean_title[:50]  # Primeiros 50 chars apenas
        }
    )
    
    return db_expense

@router.get("/", response_model=List[ExpenseResponse])
@limiter.limit("100/minute")
async def list_expenses(
    request: Request,
    skip: int = 0,
    limit: int = Query(100, le=1000),  # Máximo 1000 por request
    category_id: Optional[int] = None,
    is_paid: Optional[bool] = None,
    month: Optional[int] = Query(None, ge=1, le=12),
    year: Optional[int] = Query(None, ge=2020),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """📋 Listar Despesas (PROTEGIDO)"""
    
    query = db.query(Expense)
    
    # Aplicar filtros
    if category_id:
        query = query.filter(Expense.category_id == category_id)
    
    if is_paid is not None:
        query = query.filter(Expense.is_paid == is_paid)
    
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
    
    # Ordenar e paginar
    expenses = query.order_by(Expense.expense_date.desc()).offset(skip).limit(limit).all()
    
    # Log apenas em debug mode
    if len(expenses) > 0:
        security_manager.log_security_event(
            "EXPENSES_LISTED",
            current_user['email'],
            request.client.host,
            {"count": len(expenses), "filters_applied": bool(category_id or is_paid or month)}
        )
    
    return expenses

@router.get("/stats", response_model=ExpenseStats)
@limiter.limit("50/minute")
async def get_expenses_stats(
    request: Request,
    month: Optional[int] = Query(None, ge=1, le=12),
    year: Optional[int] = Query(None, ge=2020),
    category_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """📊 Estatísticas das Despesas (PROTEGIDO)"""
    
    query = db.query(Expense)
    
    # Aplicar filtros
    if category_id:
        query = query.filter(Expense.category_id == category_id)
    
    if month and year:
        query = query.filter(
            and_(
                extract('month', Expense.expense_date) == month,
                extract('year', Expense.expense_date) == year
            )
        )
    elif year:
        query = query.filter(extract('year', Expense.expense_date) == year)
    
    # Calcular estatísticas
    total_stats = query.with_entities(
        func.coalesce(func.sum(Expense.amount), 0).label('total_amount'),
        func.count(Expense.id).label('total_count')
    ).first()
    
    paid_stats = query.filter(Expense.is_paid == True).with_entities(
        func.coalesce(func.sum(Expense.amount), 0).label('paid_amount'),
        func.count(Expense.id).label('paid_count')
    ).first()
    
    return ExpenseStats(
        total_amount=total_stats.total_amount,
        paid_amount=paid_stats.paid_amount,
        pending_amount=total_stats.total_amount - paid_stats.paid_amount,
        total_count=total_stats.total_count,
        paid_count=paid_stats.paid_count,
        pending_count=total_stats.total_count - paid_stats.paid_count
    )

@router.put("/{expense_id}", response_model=ExpenseResponse)
@limiter.limit("30/minute")
async def update_expense(
    request: Request,
    expense_id: int,
    expense_update: ExpenseUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """✏️ Atualizar Despesa (PROTEGIDO)"""
    
    db_expense = db.query(Expense).filter(Expense.id == expense_id).first()
    if not db_expense:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Despesa não encontrada"
        )
    
    # Armazenar valores antigos para log
    old_values = {
        "amount": float(db_expense.amount) if db_expense.amount else 0,
        "title": db_expense.title,
        "is_paid": db_expense.is_paid
    }
    
    # Validar e sanitizar dados se fornecidos
    update_data = {}
    for field, value in expense_update.dict(exclude_unset=True).items():
        if field == "amount" and value is not None:
            validated_amount, _ = validate_financial_data(float(value), "temp")
            update_data[field] = validated_amount
        elif field in ["title", "description", "supplier", "invoice_number"] and value:
            update_data[field] = security_manager.sanitize_input(str(value))
        else:
            update_data[field] = value
    
    # Verificar categoria se estiver sendo atualizada
    if expense_update.category_id:
        category = db.query(Category).filter(Category.id == expense_update.category_id).first()
        if not category:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Categoria não encontrada"
            )
    
    # Aplicar atualizações
    for field, value in update_data.items():
        setattr(db_expense, field, value)
    
    db.commit()
    db.refresh(db_expense)
    
    # Log de auditoria detalhado
    security_manager.log_security_event(
        "EXPENSE_UPDATED",
        current_user['email'],
        request.client.host,
        {
            "expense_id": expense_id,
            "old_values": old_values,
            "updated_fields": list(update_data.keys())
        }
    )
    
    return db_expense

@router.patch("/{expense_id}/pay")
@limiter.limit("20/minute")
async def mark_as_paid(
    request: Request,
    expense_id: int,
    payment_method: str = "Não especificado",
    payment_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """✅ Marcar Despesa como Paga (PROTEGIDO)"""
    
    db_expense = db.query(Expense).filter(Expense.id == expense_id).first()
    if not db_expense:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Despesa não encontrada"
        )
    
    # Sanitizar método de pagamento
    clean_payment_method = security_manager.sanitize_input(payment_method)
    
    # Atualizar despesa
    old_status = db_expense.is_paid
    db_expense.is_paid = True
    db_expense.payment_date = payment_date or datetime.now()
    db_expense.payment_method = clean_payment_method
    
    db.commit()
    db.refresh(db_expense)
    
    # Log de pagamento (dados sensíveis!)
    security_manager.log_security_event(
        "EXPENSE_MARKED_PAID",
        current_user['email'],
        request.client.host,
        {
            "expense_id": expense_id,
            "amount": float(db_expense.amount),
            "payment_method": clean_payment_method,
            "was_already_paid": old_status
        }
    )
    
    return {
        "message": "Despesa marcada como paga", 
        "expense": db_expense
    }

@router.delete("/{expense_id}")
@limiter.limit("10/minute")  # Deletar é mais sensível
async def delete_expense(
    request: Request,
    expense_id: int, 
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """🗑️ Deletar Despesa (PROTEGIDO)"""
    
    db_expense = db.query(Expense).filter(Expense.id == expense_id).first()
    if not db_expense:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Despesa não encontrada"
        )
    
    # Armazenar dados para log antes de deletar
    expense_data = {
        "id": db_expense.id,
        "title": db_expense.title,
        "amount": float(db_expense.amount),
        "category_id": db_expense.category_id
    }
    
    db.delete(db_expense)
    db.commit()
    
    # Log crítico - DELEÇÃO DE DADOS
    security_manager.log_security_event(
        "EXPENSE_DELETED",
        current_user['email'],
        request.client.host,
        {
            "deleted_expense": expense_data,
            "warning": "DADOS_REMOVIDOS_PERMANENTEMENTE"
        }
    )
    
    return {"message": "Despesa deletada com sucesso"}