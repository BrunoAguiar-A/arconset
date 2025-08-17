# Pydantic schema for expenses
from pydantic import BaseModel, validator
from typing import Optional
from datetime import datetime
from decimal import Decimal
from .category import CategoryResponse

class ExpenseBase(BaseModel):
    title: str
    description: Optional[str] = None
    amount: Decimal
    expense_date: datetime
    due_date: Optional[datetime] = None
    category_id: int
    supplier: Optional[str] = None
    invoice_number: Optional[str] = None
    is_recurring: bool = False
    recurring_type: Optional[str] = None

    @validator('amount')
    def validate_amount(cls, v):
        if v <= 0:
            raise ValueError('Valor deve ser maior que zero')
        return v

class ExpenseCreate(ExpenseBase):
    pass

class ExpenseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    amount: Optional[Decimal] = None
    expense_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    category_id: Optional[int] = None
    is_paid: Optional[bool] = None
    payment_date: Optional[datetime] = None
    payment_method: Optional[str] = None
    supplier: Optional[str] = None
    invoice_number: Optional[str] = None
    is_recurring: Optional[bool] = None
    recurring_type: Optional[str] = None

    @validator('amount')
    def validate_amount(cls, v):
        if v is not None and v <= 0:
            raise ValueError('Valor deve ser maior que zero')
        return v

class ExpenseResponse(ExpenseBase):
    id: int
    is_paid: bool
    payment_date: Optional[datetime]
    payment_method: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]
    category: CategoryResponse

    class Config:
        from_attributes = True

class ExpenseStats(BaseModel):
    total_amount: Decimal
    paid_amount: Decimal
    pending_amount: Decimal
    total_count: int
    paid_count: int
    pending_count: int