"""
Gestion complète du stock magasin.

Endpoints :
  GET  /stock/                      Liste tous les produits avec leur stock
  GET  /stock/alerts                Produits en stock faible (< seuil)
  GET  /stock/{product_id}/history  Historique des mouvements d'un produit
  POST /stock/{product_id}/adjust   Ajustement manuel (admin)
"""

import uuid
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.database import get_db
from app.models.product import Product
from app.models.stock import StockMovement
from app.models.user import AdminUser
from app.utils.security import get_current_user
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


class StockAdjustRequest(BaseModel):
    quantity_change: int                        # positif = entree, negatif = correction
    movement_type: str = "ajustement"           # ajustement | reapprovisionnement
    note: Optional[str] = None


# ──────────────────────────────────────────────────────────────────────────────
#  Lecture du stock
# ──────────────────────────────────────────────────────────────────────────────

@router.get("/")
async def list_stock(db: AsyncSession = Depends(get_db)):
    """Retourne tous les produits avec leur niveau de stock."""
    result = await db.execute(select(Product).order_by(Product.name))
    products = result.scalars().all()
    return [
        {
            "product_id": str(p.id),
            "name": p.name,
            "category": p.category or "",
            "price": float(p.price),
            "stock_quantity": p.stock_quantity,
            "image_url": p.image_url,
            "low_stock": 0 < p.stock_quantity <= settings.LOW_STOCK_THRESHOLD,
            "out_of_stock": p.stock_quantity == 0,
        }
        for p in products
    ]


@router.get("/alerts")
async def low_stock_alerts(db: AsyncSession = Depends(get_db)):
    """Retourne les produits dont le stock est faible ou epuise."""
    result = await db.execute(
        select(Product)
        .where(Product.stock_quantity <= settings.LOW_STOCK_THRESHOLD)
        .order_by(Product.stock_quantity)
    )
    products = result.scalars().all()
    return {
        "count": len(products),
        "threshold": settings.LOW_STOCK_THRESHOLD,
        "products": [
            {
                "product_id": str(p.id),
                "name": p.name,
                "category": p.category or "",
                "stock_quantity": p.stock_quantity,
                "out_of_stock": p.stock_quantity == 0,
            }
            for p in products
        ],
    }


@router.get("/{product_id}/history")
async def stock_history(product_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Retourne l'historique des mouvements de stock pour un produit."""
    res = await db.execute(select(Product).where(Product.id == product_id))
    product = res.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Produit non trouve")

    moves = await db.execute(
        select(StockMovement)
        .where(StockMovement.product_id == product_id)
        .order_by(desc(StockMovement.created_at))
        .limit(100)
    )
    movements = moves.scalars().all()

    return {
        "product_id": str(product_id),
        "product_name": product.name,
        "current_stock": product.stock_quantity,
        "movements": [
            {
                "id": m.id,
                "movement_type": m.movement_type,
                "quantity_change": m.quantity_change,
                "quantity_after": m.quantity_after,
                "reference_id": m.reference_id,
                "note": m.note,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in movements
        ],
    }


# ──────────────────────────────────────────────────────────────────────────────
#  Ajustement manuel (admin)
# ──────────────────────────────────────────────────────────────────────────────

@router.post("/{product_id}/adjust")
async def adjust_stock(
    product_id: uuid.UUID,
    req: StockAdjustRequest,
    db: AsyncSession = Depends(get_db),
    current_user: AdminUser = Depends(get_current_user),
):
    """Ajustement manuel du stock (positif = reapprovisionnement, negatif = correction)."""
    res = await db.execute(select(Product).where(Product.id == product_id))
    product = res.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Produit non trouve")

    new_stock = product.stock_quantity + req.quantity_change
    if new_stock < 0:
        raise HTTPException(
            status_code=400,
            detail=f"Stock insuffisant. Stock actuel: {product.stock_quantity}, ajustement: {req.quantity_change}",
        )

    old_stock = product.stock_quantity
    product.stock_quantity = new_stock
    db.add(StockMovement(
        product_id=product_id,
        movement_type=req.movement_type,
        quantity_change=req.quantity_change,
        quantity_after=new_stock,
        note=req.note,
    ))
    await db.commit()

    logger.info(
        f"Stock '{product.name}': {old_stock} -> {new_stock} ({req.movement_type})"
    )
    return {
        "product_id": str(product_id),
        "product_name": product.name,
        "old_stock": old_stock,
        "quantity_change": req.quantity_change,
        "new_stock": new_stock,
        "movement_type": req.movement_type,
    }
