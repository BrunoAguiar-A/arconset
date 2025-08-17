# Expense model
from sqlalchemy import Column, Integer, String, DateTime, Numeric, ForeignKey, Boolean, Text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from ..database import Base

class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False, index=True)
    description = Column(Text)
    amount = Column(Numeric(10, 2), nullable=False)  # Valor com 2 casas decimais
    expense_date = Column(DateTime(timezone=True), nullable=False, index=True)
    due_date = Column(DateTime(timezone=True))  # Data de vencimento
    
    # Relacionamento com categoria
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    category = relationship("Category", back_populates="expenses")
    
    # Status da despesa
    is_paid = Column(Boolean, default=False)
    payment_date = Column(DateTime(timezone=True))
    payment_method = Column(String(50))  # Dinheiro, PIX, Cartão, etc.
    
    # Informações adicionais
    supplier = Column(String(100))  # Nome do fornecedor
    invoice_number = Column(String(50))  # Número da fatura/nota fiscal
    
    # Controle de recorrência (futuro)
    is_recurring = Column(Boolean, default=False)
    recurring_type = Column(String(20))  # monthly, yearly, etc.
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<Expense(id={self.id}, title='{self.title}', amount={self.amount})>"