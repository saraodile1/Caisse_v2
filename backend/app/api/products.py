import os
import uuid
import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.product import Product, ProductEmbedding
from app.models.user import AdminUser
from app.schemas.product import ProductCreate, ProductUpdate, ProductResponse, ProductListResponse
from app.utils.security import get_current_user
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


# ──────────────────────────────────────────────────────────────────────────────
#  Helpers
# ──────────────────────────────────────────────────────────────────────────────

async def _embedding_count(product_id, db: AsyncSession) -> int:
    res = await db.execute(
        select(func.count(ProductEmbedding.id)).where(ProductEmbedding.product_id == product_id)
    )
    return res.scalar()


def _product_response(p: Product, emb_count: int) -> ProductResponse:
    return ProductResponse(
        id=p.id,
        name=p.name,
        price=p.price,
        category=p.category,
        stock_quantity=p.stock_quantity,
        image_url=p.image_url,
        created_at=p.created_at,
        embedding_count=emb_count,
    )


# ──────────────────────────────────────────────────────────────────────────────
#  File d'attente d'entrainement (declaree AVANT /{product_id})
# ──────────────────────────────────────────────────────────────────────────────

@router.get("/training-queue")
async def get_training_queue():
    """Retourne l'etat de la file d'attente d'entrainement IA."""
    from app.services import training_queue
    return {"jobs": training_queue.get_jobs()}


# ──────────────────────────────────────────────────────────────────────────────
#  CRUD produits
# ──────────────────────────────────────────────────────────────────────────────

@router.get("/", response_model=ProductListResponse)
async def list_products(skip: int = 0, limit: int = 50, db: AsyncSession = Depends(get_db)):
    count_result = await db.execute(select(func.count(Product.id)))
    total = count_result.scalar()
    result = await db.execute(
        select(Product).order_by(Product.created_at.desc()).offset(skip).limit(limit)
    )
    products = result.scalars().all()
    product_list = []
    for p in products:
        emb_count = await _embedding_count(p.id, db)
        product_list.append(_product_response(p, emb_count))
    return ProductListResponse(products=product_list, total=total)


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Produit non trouve")
    emb_count = await _embedding_count(product_id, db)
    return _product_response(product, emb_count)


@router.post("/", response_model=ProductResponse)
async def create_product(
    product_data: ProductCreate,
    db: AsyncSession = Depends(get_db),
    current_user: AdminUser = Depends(get_current_user),
):
    product = Product(
        name=product_data.name,
        price=product_data.price,
        category=product_data.category,
        stock_quantity=product_data.stock_quantity,
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return _product_response(product, 0)


@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: uuid.UUID,
    product_data: ProductUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: AdminUser = Depends(get_current_user),
):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Produit non trouve")
    for field, value in product_data.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    await db.commit()
    await db.refresh(product)
    emb_count = await _embedding_count(product_id, db)
    return _product_response(product, emb_count)


@router.delete("/{product_id}")
async def delete_product(
    product_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: AdminUser = Depends(get_current_user),
):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Produit non trouve")
    await db.delete(product)
    await db.commit()
    return {"message": "Produit supprime avec succes"}


# ──────────────────────────────────────────────────────────────────────────────
#  Entrainement IA non-bloquant (file d'attente)
# ──────────────────────────────────────────────────────────────────────────────

@router.post("/{product_id}/train")
async def train_product(
    product_id: uuid.UUID,
    images: List[UploadFile] = File(...),
    force_retrain: bool = Query(False, description="Supprime les anciens embeddings et reentrainement depuis zero."),
    db: AsyncSession = Depends(get_db),
    current_user: AdminUser = Depends(get_current_user),
):
    """
    Recoit les photos, les sauvegarde sur disque, puis place l'extraction
    EfficientNet-B4 en file d'attente (retour immediat).
    Progression : GET /products/training-queue.
    """
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Produit non trouve")

    if len(images) > 10:
        raise HTTPException(status_code=400, detail="Maximum 10 images par entrainement")

    product_dir = os.path.join(settings.UPLOAD_DIR, "products", str(product_id))
    os.makedirs(product_dir, exist_ok=True)

    view_labels = ["face", "dessus", "gauche", "droite", "arriere",
                   "vue_5", "vue_6", "vue_7", "vue_8", "vue_9"]
    image_entries = []
    first_image_rel_path = None

    for i, image_file in enumerate(images):
        contents = await image_file.read()
        ext = os.path.splitext(image_file.filename or "")[1] or ".jpg"
        label = view_labels[i] if i < len(view_labels) else f"vue_{i}"
        filename = f"{label}{ext}"
        img_path = os.path.join(product_dir, filename)
        with open(img_path, "wb") as f:
            f.write(contents)
        if first_image_rel_path is None:
            first_image_rel_path = f"/uploads/products/{product_id}/{filename}"
        image_entries.append({"path": img_path, "label": label})

    from app.services import training_queue
    job_id = training_queue.enqueue(
        product_id=str(product_id),
        product_name=product.name,
        image_entries=image_entries,
        force_retrain=force_retrain,
        first_image_rel_path=first_image_rel_path or "",
    )

    return {
        "job_id": job_id,
        "product_id": str(product_id),
        "product_name": product.name,
        "images_received": len(image_entries),
        "status": "queued",
        "message": f"{len(image_entries)} photo(s) recues — entrainement en file d'attente (job {job_id}).",
    }


@router.delete("/{product_id}/embeddings")
async def reset_product_embeddings(
    product_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: AdminUser = Depends(get_current_user),
):
    """Supprime tous les embeddings d'un produit."""
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Produit non trouve")
    await db.execute(delete(ProductEmbedding).where(ProductEmbedding.product_id == product_id))
    await db.commit()
    return {"message": f"Embeddings supprimes pour '{product.name}'"}


@router.get("/{product_id}/embeddings")
async def get_product_embeddings(product_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ProductEmbedding).where(ProductEmbedding.product_id == product_id)
    )
    embeddings = result.scalars().all()
    return {
        "product_id": str(product_id),
        "count": len(embeddings),
        "embeddings": [
            {"id": e.id, "image_path": e.image_path, "view_angle": e.view_angle}
            for e in embeddings
        ],
    }
