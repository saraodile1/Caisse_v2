"""
AI Service — EfficientNet-B4 feature extractor + pgvector cosine search.

Architecture:
  - EfficientNet-B4 (torchvision, poids ImageNet) : extracteur de features 1792-dim,
    bien plus discriminant que ResNet18 (512-dim) ou YOLO pour la reconnaissance
    de produits spécifiques enregistrés par l'admin.
  - Pas de modèle YOLO générique : toute la connaissance vient des photos uploadées
    par l'admin en temps réel via la webcam.
  - Augmentation automatique à l'entraînement : chaque photo génère N variantes
    (rotations, flip, luminosité, contraste, zoom) pour enrichir le modèle sans
    effort supplémentaire de l'admin.
  - Détection live : multi-crop de la frame (centre + 4 coins) → 5 embeddings →
    vote majoritaire sur la similarité cosinus avec pgvector.
  - Smart-skip : si le produit a déjà des embeddings et que force_retrain=False,
    on n'ajoute que les nouvelles photos (pas de doublon).
"""

import logging
from pathlib import Path
import numpy as np
import cv2
import torch
import torch.nn as nn
from torchvision.models import efficientnet_b4, EfficientNet_B4_Weights
from torchvision import transforms
from PIL import Image, ImageEnhance, ImageFilter
import random

try:
    from ultralytics import YOLO as UltralyticsYOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False

logger = logging.getLogger(__name__)

# Dimension des embeddings EfficientNet-B4
EMBEDDING_DIM = 1792

# Seuil de similarité cosinus pour accepter une identification
# 0.50 = bon compromis : assez sélectif pour éviter les faux positifs,
# assez bas pour capter les produits même avec un angle ou éclairage différent.
SIMILARITY_THRESHOLD = 0.50

# Nombre de variantes d'augmentation par image d'entraînement
AUGMENTATION_COUNT = 8


class AIService:
    def __init__(self):
        self.model = None
        self.yolo_model = None
        self.transform_infer = None   # transform minimal pour l'inférence
        self.transform_train = None   # transform + augmentation pour l'entraînement
        self._initialized = False
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    # ------------------------------------------------------------------ #
    #  Initialisation                                                      #
    # ------------------------------------------------------------------ #

    def initialize(self):
        if self._initialized:
            return
        logger.info("🔧 Chargement EfficientNet-B4 (feature extractor)...")
        base = efficientnet_b4(weights=EfficientNet_B4_Weights.DEFAULT)
        # Retirer le classificateur final : on veut les features avgpool (1792-dim)
        self.model = nn.Sequential(*list(base.children())[:-1])
        self.model.eval()
        self.model = self.model.to(self.device)
        logger.info(f"Device : {self.device}")

        # Normalisation ImageNet standard
        normalize = transforms.Normalize(
            mean=[0.485, 0.456, 0.406],
            std=[0.229, 0.224, 0.225]
        )

        # Transform pour l'inférence : 380px — DOIT correspondre à la taille
        # utilisée lors de l'entraînement (sinon les vecteurs en DB sont incompatibles)
        self.transform_infer = transforms.Compose([
            transforms.Resize((380, 380)),
            transforms.CenterCrop(380),
            transforms.ToTensor(),
            normalize,
        ])

        # Transform de base pour l'entraînement (avant augmentation PIL)
        self.transform_train = transforms.Compose([
            transforms.Resize((400, 400)),
            transforms.RandomCrop(380),
            transforms.ToTensor(),
            normalize,
        ])

        self._initialized = True

        # Compiler le modèle avec TorchScript pour accélérer l'inférence (~25%)
        try:
            dummy = torch.zeros(1, 3, 380, 380).to(self.device)
            with torch.no_grad():
                self.model = torch.jit.trace(self.model, dummy)
            logger.info("✅ EfficientNet-B4 prêt — TorchScript activé (inférence accélérée)")
        except Exception as e:
            logger.warning(f"⚠️  TorchScript indisponible ({e}) — mode normal")
            logger.info("✅ EfficientNet-B4 prêt (embeddings 1792-dim)")

        # Warm-up : déclenche la compilation JIT des kernels CPU/GPU
        # Évite la latence sur la première vraie frame (4s → ~0.5s)
        try:
            warmup = torch.zeros(6, 3, 380, 380).to(self.device)
            with torch.inference_mode():
                _ = self.model(warmup)
            logger.info("✅ Warm-up pass effectué (6 crops × 380px)")
        except Exception as e:
            logger.warning(f"⚠️  Warm-up échoué : {e}")

        self._init_yolo()

    def _init_yolo(self):
        """Charge le modèle YOLO pour la détection de régions (multi-produit)."""
        if not YOLO_AVAILABLE:
            logger.warning("⚠️  ultralytics non installé — YOLO désactivé (pip install ultralytics)")
            return
        base = Path(__file__).parent.parent.parent  # backend/
        for candidate in ["best_caisse.pt", "best.pt", "yolo11n.pt"]:
            p = base / candidate
            if p.exists():
                try:
                    self.yolo_model = UltralyticsYOLO(str(p))
                    logger.info(f"✅ YOLO chargé : {candidate}")
                    return
                except Exception as e:
                    logger.warning(f"⚠️  YOLO {candidate} échec : {e}")
        logger.warning("⚠️  Aucun modèle YOLO trouvé — fallback crop central uniquement")

    def _ensure_initialized(self):
        if not self._initialized:
            self.initialize()

    # ------------------------------------------------------------------ #
    #  Extraction d'embedding                                             #
    # ------------------------------------------------------------------ #

    def _to_pil(self, image: np.ndarray) -> Image.Image:
        """Convertit un tableau numpy BGR (OpenCV) en PIL RGB."""
        if len(image.shape) == 3 and image.shape[2] == 3:
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        else:
            rgb = image
        return Image.fromarray(rgb)

    def _extract_embedding_from_tensor(self, tensor: torch.Tensor) -> np.ndarray:
        """Passe un tensor normalisé dans le modèle et retourne un vecteur L2-normalisé."""
        with torch.no_grad():
            feat = self.model(tensor.unsqueeze(0).to(self.device))
            vec = feat.squeeze().cpu().numpy()
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec

    def extract_embedding(self, image: np.ndarray) -> list:
        """Extrait un embedding 1792-dim depuis une image numpy (BGR)."""
        self._ensure_initialized()
        pil = self._to_pil(image)
        tensor = self.transform_infer(pil)
        return self._extract_embedding_from_tensor(tensor).tolist()

    def extract_embeddings_batch(self, images: list) -> list:
        """
        Inférence groupée : un seul passage dans le modèle pour N crops.
        ~N× plus rapide que N appels individuels à extract_embedding.
        """
        self._ensure_initialized()
        if not images:
            return []
        tensors = [self.transform_infer(self._to_pil(img)) for img in images]
        batch = torch.stack(tensors).to(self.device)   # (N, 3, 380, 380)
        with torch.inference_mode():                    # plus rapide que no_grad
            feats = self.model(batch)                   # (N, 1792, 1, 1)
            vecs = feats.reshape(len(images), -1).cpu().numpy()  # (N, 1792)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms = np.where(norms > 0, norms, 1.0)
        normalized = vecs / norms
        return [row.tolist() for row in normalized]

    # ------------------------------------------------------------------ #
    #  Augmentation de données                                            #
    # ------------------------------------------------------------------ #

    def _augment_pil(self, pil: Image.Image) -> list:
        """
        Génère AUGMENTATION_COUNT variantes d'une image PIL.
        Chaque variante combine des transformations aléatoires légères :
        rotation, flip, luminosité, contraste, saturation, flou doux.
        """
        augmented = []
        for _ in range(AUGMENTATION_COUNT):
            img = pil.copy()

            # Rotation légère (-25° à +25°)
            angle = random.uniform(-25, 25)
            img = img.rotate(angle, resample=Image.BILINEAR, expand=False)

            # Flip horizontal 50%
            if random.random() > 0.5:
                img = img.transpose(Image.FLIP_LEFT_RIGHT)

            # Luminosité (0.6 à 1.5)
            img = ImageEnhance.Brightness(img).enhance(random.uniform(0.6, 1.5))

            # Contraste (0.7 à 1.4)
            img = ImageEnhance.Contrast(img).enhance(random.uniform(0.7, 1.4))

            # Saturation (0.7 à 1.4)
            img = ImageEnhance.Color(img).enhance(random.uniform(0.7, 1.4))

            # Flou doux 30%
            if random.random() > 0.7:
                img = img.filter(ImageFilter.GaussianBlur(radius=random.uniform(0.3, 1.2)))

            # Zoom léger (crop 85%–100% de la taille puis resize)
            w, h = img.size
            scale = random.uniform(0.85, 1.0)
            new_w, new_h = int(w * scale), int(h * scale)
            left = random.randint(0, w - new_w)
            top = random.randint(0, h - new_h)
            img = img.crop((left, top, left + new_w, top + new_h)).resize((w, h), Image.BILINEAR)

            augmented.append(img)
        return augmented

    # ------------------------------------------------------------------ #
    #  Entraînement produit (upload photos)                               #
    # ------------------------------------------------------------------ #

    def process_training_image(self, image: np.ndarray) -> tuple[list, list, np.ndarray]:
        """
        Traite une image d'entraînement :
          1. Crop centré intelligent (80% de la zone centrale)
          2. Génère AUGMENTATION_COUNT variantes par augmentation
          3. Extrait l'embedding de chaque variante
          4. Retourne (liste_embeddings, liste_images_augmentées, crop_original)

        Retourne: (embeddings: list[list[float]], aug_images: list[np.ndarray], crop: np.ndarray)
        """
        self._ensure_initialized()

        # Crop centré à 85% pour supprimer le bruit de fond du pourtour
        crop = self._smart_center_crop(image, ratio=0.85)
        if crop.size == 0:
            crop = image

        pil_crop = self._to_pil(crop)

        # Embedding de l'image originale
        tensor_orig = self.transform_infer(pil_crop)
        emb_orig = self._extract_embedding_from_tensor(tensor_orig).tolist()

        # Embeddings des variantes augmentées
        aug_pils = self._augment_pil(pil_crop)
        embeddings = [emb_orig]
        aug_images = []
        for aug_pil in aug_pils:
            tensor = self.transform_train(aug_pil)
            emb = self._extract_embedding_from_tensor(tensor).tolist()
            embeddings.append(emb)
            # Reconvertir en numpy BGR pour sauvegarde optionnelle
            aug_np = cv2.cvtColor(np.array(aug_pil), cv2.COLOR_RGB2BGR)
            aug_images.append(aug_np)

        return embeddings, aug_images, crop

    def _smart_center_crop(self, image: np.ndarray, ratio: float = 0.85) -> np.ndarray:
        """Crop centré sur la zone principale de l'image."""
        h, w = image.shape[:2]
        new_h, new_w = int(h * ratio), int(w * ratio)
        top = (h - new_h) // 2
        left = (w - new_w) // 2
        return image[top:top + new_h, left:left + new_w]

    # ------------------------------------------------------------------ #
    #  Détection YOLO multi-produit (live)                                #
    # ------------------------------------------------------------------ #

    # ------------------------------------------------------------------ #
    #  Génération des régions candidates (sans YOLO)                       #
    # ------------------------------------------------------------------ #

    def detect_regions_grid(self, frame: np.ndarray) -> list:
        """
        6 crops couvrant les 4 coins + centre + pleine frame.

        Stratégie : quand plusieurs produits sont visibles en même temps,
        chaque coin isole un produit distinct.
          - Pleine frame  : produit qui remplit l'écran (1 article seul)
          - Coin HG/HD/BG/BD : ~55%×65% du cadre, couvre chaque coin indépendamment
          - Centre        : produits au milieu / qui se chevauchent au centre
        Total : 6 crops.
        """
        h, w = frame.shape[:2]

        # Taille des quadrants : 55% largeur × 65% hauteur avec chevauchement ~10%
        qw = int(w * 0.55)
        qh = int(h * 0.65)

        regions = [
            (0,          0,          w,          h         ),  # pleine frame
            (0,          0,          qw,         qh        ),  # coin haut-gauche
            (w - qw,     0,          w,          qh        ),  # coin haut-droite
            (0,          h - qh,     qw,         h         ),  # coin bas-gauche
            (w - qw,     h - qh,     w,          h         ),  # coin bas-droite
            ((w-qw)//2,  (h-qh)//2,  (w+qw)//2,  (h+qh)//2),  # centre
        ]

        return [(x1, y1, x2, y2) for x1, y1, x2, y2 in regions
                if (x2 - x1) >= 60 and (y2 - y1) >= 60]

    # ------------------------------------------------------------------ #
    #  Annotation frame multi-produit                                     #
    # ------------------------------------------------------------------ #

    # Palette BGR de couleurs distinctes pour les produits identifiés
    _BOX_COLORS = [
        (22, 160, 30),    # vert
        (255, 130, 0),    # bleu-vif (BGR → orange visuel)
        (200, 30, 200),   # violet
        (0, 215, 255),    # jaune
        (0, 80, 255),     # rouge-vif
        (20, 220, 220),   # cyan
        (255, 20, 147),   # rose
    ]

    def annotate_frame_multi(self, image: np.ndarray, detections: list) -> np.ndarray:
        """
        Annote la frame avec N boîtes englobantes (multi-produit).
        detections : liste de dicts {bbox, product_name, similarity, price, identified}
        """
        annotated = image.copy()
        identified = [d for d in detections if d.get("identified")]
        unknown = [d for d in detections if not d.get("identified")]

        if not detections:
            cv2.putText(annotated, "En attente d'un produit...",
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 140, 255), 2)
            return annotated

        for i, det in enumerate(identified):
            color = self._BOX_COLORS[i % len(self._BOX_COLORS)]
            count = det.get("count", 1)
            # Dessiner toutes les instances (bboxes list) ou la bbox principale
            all_bboxes = det.get("bboxes") or ([det["bbox"]] if det.get("bbox") else [])
            for bbox in all_bboxes:
                x1, y1, x2, y2 = [int(v) for v in bbox]
                cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            # Label sur la première (meilleure) bbox
            if not all_bboxes:
                continue
            x1, y1, x2, y2 = [int(v) for v in all_bboxes[0]]
            prefix = f"{count}\u00d7 " if count > 1 else ""
            label = f"{prefix}{det['product_name']}  {det['similarity']:.0%}  {det['price']:.0f} FCFA"
            text_size, baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
            ty = y1 - 8 if y1 > 30 else y2 + text_size[1] + 10
            cv2.rectangle(annotated,
                          (x1, ty - text_size[1] - 6),
                          (x1 + text_size[0] + 6, ty + baseline),
                          color, -1)
            cv2.putText(annotated, label, (x1 + 3, ty - 3),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)

        # Boîtes grises pour les objets détectés par YOLO mais non reconnus
        for det in unknown:
            bbox = det.get("bbox")
            if not bbox:
                continue
            x1, y1, x2, y2 = [int(v) for v in bbox]
            cv2.rectangle(annotated, (x1, y1), (x2, y2), (130, 130, 130), 1)

        return annotated

    # ------------------------------------------------------------------ #
    #  Détection legacy (crop central unique — fallback)                  #
    # ------------------------------------------------------------------ #

    def extract_multi_crop_embeddings(self, image: np.ndarray) -> list:
        """
        Fallback : extrait un embedding depuis le crop central de la frame.
        Utilisé quand YOLO ne détecte aucun objet.
        """
        self._ensure_initialized()
        h, w = image.shape[:2]
        crops = []

        crops.append(self._smart_center_crop(image, 0.85))

        r = 0.70
        ch, cw = int(h * r), int(w * r)
        offsets = [
            (0, 0),
            (0, w - cw),
            (h - ch, 0),
            (h - ch, w - cw),
        ]
        for top, left in offsets:
            crops.append(image[top:top + ch, left:left + cw])

        embeddings = []
        for crop in crops:
            if crop.size == 0:
                continue
            emb = self.extract_embedding(crop)
            embeddings.append(emb)

        return embeddings

    # ------------------------------------------------------------------ #
    #  Annotation frame                                                   #
    # ------------------------------------------------------------------ #

    def annotate_frame(self, image: np.ndarray, product_name: str,
                       similarity: float, price: float, identified: bool) -> np.ndarray:
        """
        Annote une frame avec le produit identifié (ou 'Inconnu') et son score.
        Dessine un rectangle autour de la zone centrale + étiquette.
        """
        annotated = image.copy()
        h, w = annotated.shape[:2]

        r = 0.85
        ch, cw = int(h * r), int(w * r)
        top = (h - ch) // 2
        left = (w - cw) // 2
        x1, y1, x2, y2 = left, top, left + cw, top + ch

        color = (22, 136, 28) if identified else (0, 140, 255)  # vert ou orange
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)

        if identified:
            label = f"{product_name}  {similarity:.0%}  {price:.0f} FCFA"
        else:
            label = f"Inconnu ({similarity:.0%})"

        text_size, baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        ty = y1 - 8 if y1 > 30 else y2 + text_size[1] + 8
        cv2.rectangle(annotated,
                      (x1, ty - text_size[1] - 6),
                      (x1 + text_size[0] + 6, ty + baseline),
                      color, -1)
        cv2.putText(annotated, label, (x1 + 3, ty - 3),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        return annotated


# Singleton instance
ai_service = AIService()
