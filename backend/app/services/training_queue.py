"""
File d'attente d'entraînement IA — non-bloquante.

Flux :
  1. L'admin soumet des photos via POST /products/{id}/train.
  2. Les images sont sauvegardées sur disque immédiatement.
  3. Un job est créé et placé dans la file (asyncio.Queue).
  4. L'API répond immédiatement → l'admin peut passer au produit suivant.
  5. Le worker asyncio traite les jobs séquentiellement en arrière-plan.
"""

import asyncio
import uuid
import logging
import os
from datetime import datetime
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

# ── État global ──────────────────────────────────────────────────────────────
_queue: asyncio.Queue = asyncio.Queue()
_jobs: Dict[str, Dict[str, Any]] = {}


# ── API publique ─────────────────────────────────────────────────────────────

def enqueue(
    product_id: str,
    product_name: str,
    image_entries: List[dict],  # [{"path": str, "label": str}]
    force_retrain: bool,
    first_image_rel_path: str,
) -> str:
    """Crée un job d'entraînement et l'ajoute à la file. Retourne le job_id."""
    job_id = str(uuid.uuid4())[:8]
    job = {
        "job_id": job_id,
        "product_id": product_id,
        "product_name": product_name,
        "image_entries": image_entries,
        "force_retrain": force_retrain,
        "first_image_rel_path": first_image_rel_path,
        "status": "queued",       # queued | running | done | error
        "created_at": datetime.now().isoformat(),
        "finished_at": None,
        "message": None,
        "error": None,
    }
    _jobs[job_id] = job
    _queue.put_nowait(job.copy())
    logger.info(
        f"[Queue] Job {job_id} enqueued for '{product_name}' "
        f"({len(image_entries)} images). Queue size: {_queue.qsize()}"
    )
    return job_id


def get_jobs() -> list:
    """Retourne les 100 derniers jobs, du plus récent au plus ancien."""
    return sorted(_jobs.values(), key=lambda j: j["created_at"], reverse=True)[:100]


def get_job(job_id: str) -> dict:
    return _jobs.get(job_id)


# ── Worker ────────────────────────────────────────────────────────────────────

async def _process_job(job: dict) -> None:
    """Traite un job : extraction EfficientNet-B4 + stockage des embeddings."""
    import cv2
    from sqlalchemy import select, delete
    from app.database import async_session
    from app.models.product import Product, ProductEmbedding
    from app.services.ai_service import ai_service

    job_id = job["job_id"]
    product_id = job["product_id"]
    image_entries = job["image_entries"]
    force_retrain = job["force_retrain"]
    first_image_rel_path = job["first_image_rel_path"]

    _jobs[job_id]["status"] = "running"
    logger.info(f"[Queue] Job {job_id}: training '{job['product_name']}'")

    embeddings_created = 0
    loop = asyncio.get_event_loop()

    async with async_session() as db:
        try:
            res = await db.execute(select(Product).where(Product.id == product_id))
            product = res.scalar_one_or_none()
            if not product:
                raise ValueError(f"Produit {product_id} non trouvé")

            if force_retrain:
                await db.execute(
                    delete(ProductEmbedding).where(
                        ProductEmbedding.product_id == product_id
                    )
                )
                await db.flush()
                logger.info(f"[Queue] Job {job_id}: anciens embeddings supprimés (force_retrain)")

            for i, entry in enumerate(image_entries):
                img_path = entry["path"]
                label = entry["label"]

                img = cv2.imread(img_path)
                if img is None:
                    logger.warning(f"[Queue] Job {job_id}: image illisible {img_path}")
                    continue

                # Extraction EfficientNet-B4 + augmentation (CPU-intensif → thread)
                embeddings_list, aug_images, crop = await loop.run_in_executor(
                    None, ai_service.process_training_image, img
                )

                # Sauvegarder le crop
                dir_ = os.path.dirname(img_path)
                filename = os.path.basename(img_path)
                cv2.imwrite(os.path.join(dir_, f"crop_{filename}"), crop)

                # Sauvegarder les images augmentées
                ext = os.path.splitext(filename)[1]
                for j, aug_img in enumerate(aug_images):
                    cv2.imwrite(os.path.join(dir_, f"aug_{label}_{j}{ext}"), aug_img)

                # Stocker les embeddings (original + augmentés)
                for j, emb in enumerate(embeddings_list):
                    angle = label if j == 0 else f"{label}_aug{j}"
                    db.add(ProductEmbedding(
                        product_id=product_id,
                        embedding=emb,
                        image_path=f"/uploads/products/{product_id}/{filename}",
                        view_angle=angle,
                    ))
                    embeddings_created += 1

            # Mettre à jour l'image principale du produit
            if first_image_rel_path and (not product.image_url or force_retrain):
                product.image_url = first_image_rel_path

            await db.commit()

            _jobs[job_id]["status"] = "done"
            _jobs[job_id]["finished_at"] = datetime.now().isoformat()
            _jobs[job_id]["message"] = (
                f"{embeddings_created} embeddings créés pour '{product.name}'"
            )
            logger.info(f"[Queue] Job {job_id}: terminé — {embeddings_created} embeddings")

        except Exception as e:
            await db.rollback()
            _jobs[job_id]["status"] = "error"
            _jobs[job_id]["finished_at"] = datetime.now().isoformat()
            _jobs[job_id]["error"] = str(e)
            logger.error(f"[Queue] Job {job_id} échoué : {e}")


async def worker() -> None:
    """Worker asyncio — tourne en permanence, traite un job à la fois."""
    logger.info("[Queue] Training queue worker démarré")
    while True:
        try:
            job = await _queue.get()
            await _process_job(job)
            _queue.task_done()
        except asyncio.CancelledError:
            logger.info("[Queue] Training queue worker arrêté")
            break
        except Exception as e:
            logger.error(f"[Queue] Erreur inattendue du worker : {e}")
