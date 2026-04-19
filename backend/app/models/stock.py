import uuid
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.database import Base


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
    )
    # vente | ajustement | reapprovisionnement
    movement_type = Column(String(50), nullable=False)
    # negatif = sortie de stock, positif = entree
    quantity_change = Column(Integer, nullable=False)
    # stock apres le mouvement
    quantity_after = Column(Integer, nullable=False)
    # reference externe : invoice_id pour les ventes
    reference_id = Column(String(255), nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    product = relationship("Product", back_populates="stock_movements")
