"""
WebSocket — détection multi-produit en temps réel.

Pipeline :
  1. Frame base64 reçue du frontend via WebSocket.
  2. Grille de 6 crops (4 coins + centre + pleine frame) — aucun modèle pré-entraîné.
  3. Batch EfficientNet-B4 → 1 seul forward pass pour tous les crops.
  4. Recherche cosinus en mémoire (cache numpy, < 1ms) → produit le plus similaire.
  5. Dédoublonnage spatial → résultat multi-produit propre.
"""

import base64
import json
import logging
import asyncio
import time as _time

import cv2
import numpy as np
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import text

from app.database import async_session
from app.services.ai_service import ai_service
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()

SIMILARITY_THRESHOLD = settings.SIMILARITY_THRESHOLD
EMBEDDING_DIM = 1792


# ────────────────────────────────────────────────────────────────────────────
#  Cache mémoire des embeddings
#  Remplace les requêtes pgvector à chaque frame → < 1ms au lieu de 30-50ms
# ────────────────────────────────────────────────────────────────────────────

class EmbeddingCache:
    """
    Cache numpy de TOUS les embeddings produit.
    Rechargement automatique toutes les TTL secondes depuis la DB.
    Recherche cosinus : < 1ms pour 1000 embeddings x 1792-dim (vs 30-50ms pgvector).
    """
    def __init__(self):
        self._embeddings = None     # (N, 1792) normalisé L2
        self._product_ids = []
        self._products = {}         # pid -> {product_name, price}
        self._loaded_at = 0.0
        self._TTL = 10.0            # secondes

    async def ensure_fresh(self):
        """Recharge si TTL expiré. Retourne True si des embeddings existent."""
        if (self._embeddings is not None
                and _time.monotonic() - self._loaded_at < self._TTL):
            return len(self._embeddings) > 0
        await self._reload()
        return self._embeddings is not None and len(self._embeddings) > 0

    async def _reload(self):
        try:
            async with async_session() as db:
                result = await db.execute(text("""
                    SELECT pe.embedding::text, pe.product_id::text, p.name, p.price
                    FROM product_embeddings pe
                    JOIN products p ON p.id = pe.product_id
                """))
                rows = result.fetchall()

            if not rows:
                self._embeddings = None
                self._product_ids = []
                self._products = {}
                self._loaded_at = _time.monotonic()
                return

            vecs, pids, products = [], [], {}
            for emb_str, pid, name, price in rows:
                try:
                    vec = np.fromstring(emb_str.strip('[]'), dtype=np.float32, sep=',')
                    if len(vec) != EMBEDDING_DIM:
                        continue
                    vecs.append(vec)
                    pids.append(pid)
                    if pid not in products:
                        products[pid] = {"product_name": name, "price": float(price)}
                except Exception:
                    continue

            if not vecs:
                self._embeddings = None
                return

            arr = np.array(vecs, dtype=np.float32)
            norms = np.linalg.norm(arr, axis=1, keepdims=True)
            self._embeddings = arr / np.where(norms > 0, norms, 1.0)
            self._product_ids = pids
            self._products = products
            self._loaded_at = _time.monotonic()
            logger.info(f"Cache embeddings rechargé : {len(pids)} vecteurs, {len(products)} produits")
        except Exception as e:
            logger.error(f"Erreur rechargement cache embeddings : {e}")

    def find_best(self, query_embedding):
        """
        Recherche cosinus en mémoire numpy.
        Retourne le produit le plus similaire si sim >= SIMILARITY_THRESHOLD, sinon None.
        """
        if self._embeddings is None or len(self._embeddings) == 0:
            return None
        q = np.array(query_embedding, dtype=np.float32)
        sims = self._embeddings @ q     # dot product = cosinus (vecteurs normalisés L2)
        best_idx = int(np.argmax(sims))
        best_sim = float(sims[best_idx])
        if best_sim < SIMILARITY_THRESHOLD:
            return None
        pid = self._product_ids[best_idx]
        prod = self._products.get(pid, {})
        return {
            "product_id":   pid,
            "product_name": prod.get("product_name", "Inconnu"),
            "price":        prod.get("price", 0.0),
            "similarity":   best_sim,
        }

    def invalidate(self):
        """Force un rechargement au prochain appel (apres entrainement d'un produit)."""
        self._loaded_at = 0.0


embedding_cache = EmbeddingCache()


# ────────────────────────────────────────────────────────────────────────────
#  Detection de scene statique
# ────────────────────────────────────────────────────────────────────────────

def _frames_similar(a, b, threshold=0.04):
    """
    True si les deux frames sont quasi-identiques.
    Compare des thumbnails 64x48 pour rester < 0.5ms.
    threshold = 0.04 : 4% de variation pixel moyen requis pour considerer la scene changee.
    """
    ta = cv2.resize(a, (64, 48), interpolation=cv2.INTER_LINEAR)
    tb = cv2.resize(b, (64, 48), interpolation=cv2.INTER_LINEAR)
    return np.mean(np.abs(ta.astype(np.float32) - tb.astype(np.float32))) < threshold * 255.0


# ────────────────────────────────────────────────────────────────────────────
#  Dedoublonnage spatial des detections
# ────────────────────────────────────────────────────────────────────────────

def _count_instances(raw):
    """
    Regroupe par product_id et identifie les instances spatialement distinctes.
    Deux detections du meme produit sont distinctes si leurs centres sont
    eloignes de plus de DIST_THRESHOLD (fraction de la diagonale normalisee).
    """
    DIST_THRESHOLD = 0.22

    groups = {}
    for det in raw:
        if det.get("product_id"):
            groups.setdefault(det["product_id"], []).append(det)

    final = []
    for pid, dets in groups.items():
        dets.sort(key=lambda d: d["similarity"], reverse=True)
        instances = []

        for det in dets:
            bbox = det["bbox"]
            cx = (bbox[0] + bbox[2]) / 2
            cy = (bbox[1] + bbox[3]) / 2
            is_new = True
            for prev in instances:
                pb = prev["bbox"]
                dist = ((cx - (pb[0]+pb[2])/2)**2 +
                        (cy - (pb[1]+pb[3])/2)**2) ** 0.5 / 1.414
                if dist < DIST_THRESHOLD:
                    is_new = False
                    break
            if is_new:
                instances.append(det)

        best = instances[0]
        final.append({
            "product_id":   best["product_id"],
            "product_name": best["product_name"],
            "price":        best["price"],
            "similarity":   best["similarity"],
            "count":        len(instances),
            "bboxes":       [inst["bbox"] for inst in instances],
        })

    return final


# ────────────────────────────────────────────────────────────────────────────
#  Traitement d'une frame
# ────────────────────────────────────────────────────────────────────────────

async def process_frame(image):
    """
    Pipeline complet :
      1. Grille de 6 crops (4 coins + centre + pleine frame)
      2. Batch EfficientNet-B4 (1 seul forward pass pour tous les crops)
      3. Recherche cosinus en memoire (cache numpy, < 1ms)
      4. Dedoublonnage spatial -> resultat multi-produit
    """
    loop = asyncio.get_running_loop()

    h, w = image.shape[:2]
    if w > 640:
        scale = 640 / w
        image = cv2.resize(image, (640, int(h * scale)), interpolation=cv2.INTER_LINEAR)
        h, w = image.shape[:2]

    if not await embedding_cache.ensure_fresh():
        return {"detections": [], "message": "Aucun produit entraine"}

    regions = await loop.run_in_executor(None, ai_service.detect_regions_grid, image)

    crops_with_bbox = []
    for bbox in regions:
        x1, y1, x2, y2 = bbox
        crop = image[y1:y2, x1:x2]
        if crop.size > 0:
            crops_with_bbox.append((bbox, crop))

    if not crops_with_bbox:
        return {"detections": []}

    embeddings = await loop.run_in_executor(
        None, ai_service.extract_embeddings_batch, [c for _, c in crops_with_bbox]
    )

    raw = []
    for (bbox, _), emb in zip(crops_with_bbox, embeddings):
        match = embedding_cache.find_best(emb)
        if match:
            x1, y1, x2, y2 = bbox
            raw.append({
                "bbox":         [x1/w, y1/h, x2/w, y2/h],
                "product_id":   match["product_id"],
                "product_name": match["product_name"],
                "price":        match["price"],
                "similarity":   match["similarity"],
            })

    if not raw:
        return {"detections": []}

    return {"detections": _count_instances(raw)}


# ────────────────────────────────────────────────────────────────────────────
#  WebSocket endpoint
# ────────────────────────────────────────────────────────────────────────────

@router.websocket("/detection")
async def detection_websocket(websocket: WebSocket):
    await websocket.accept()
    logger.info("WebSocket connecte — pipeline EfficientNet-B4 multi-produit (cache numpy)")

    latest_frame = None
    processing = False
    frame_lock = asyncio.Lock()
    last_processed_frame = None
    last_result = {"detections": []}
    last_send_ts = 0.0
    RESEND_INTERVAL = 0.4   # re-envoyer last_result toutes les 400ms si scene statique

    async def process_latest():
        nonlocal latest_frame, processing, last_processed_frame, last_result, last_send_ts

        while True:
            frame_to_process = None
            is_similar = False

            async with frame_lock:
                if latest_frame is not None and not processing:
                    if (last_processed_frame is not None
                            and _frames_similar(latest_frame, last_processed_frame)):
                        latest_frame = None
                        is_similar = True
                    else:
                        frame_to_process = latest_frame
                        latest_frame = None
                        processing = True

            # Scene statique : re-envoyer le dernier resultat periodiquement.
            # Cela maintient le panier actif ET permet la detection de disparition
            # (quand un produit est retire, last_result devient vide et le panier se vide).
            if is_similar:
                now = _time.monotonic()
                if now - last_send_ts >= RESEND_INTERVAL:
                    last_send_ts = now
                    try:
                        await websocket.send_json(last_result)
                    except Exception:
                        return
                await asyncio.sleep(0.01)
                continue

            if frame_to_process is None:
                await asyncio.sleep(0.01)
                continue

            try:
                result = await process_frame(frame_to_process)
                last_processed_frame = frame_to_process
                last_result = result
                last_send_ts = _time.monotonic()
                await websocket.send_json(result)
            except Exception as e:
                logger.error(f"Erreur traitement frame : {e}")
                try:
                    await websocket.send_json({"error": str(e)})
                except Exception:
                    return
            finally:
                async with frame_lock:
                    processing = False

    processor_task = asyncio.create_task(process_latest())

    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)

            if msg.get("type") == "frame":
                frame_data = msg["data"]
                if "," in frame_data:
                    frame_data = frame_data.split(",")[1]
                img_bytes = base64.b64decode(frame_data)
                nparr = np.frombuffer(img_bytes, np.uint8)
                frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                if frame is None:
                    await websocket.send_json({"error": "Decodage image echoue"})
                    continue
                async with frame_lock:
                    latest_frame = frame

            elif msg.get("type") == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        logger.info("WebSocket deconnecte")
    except Exception as e:
        logger.error(f"Erreur WebSocket : {e}")
    finally:
        processor_task.cancel()
        try:
            await websocket.close()
        except Exception:
            pass