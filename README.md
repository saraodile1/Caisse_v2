# automaticCHECK — Guide complet

## Vue d'ensemble

**automaticCHECK** est une caisse automatique intelligente :  
la caméra détecte **plusieurs produits simultanément** et les ajoute au panier.

| Technologie | Rôle |
|---|---|
| YOLO11n (Ultralytics) | Localisation des objets → boîtes englobantes |
| EfficientNet-B4 (torchvision) | Identification par similarité cosinus (embeddings 1792-dim) |
| pgvector (HNSW) | Recherche vectorielle ultra-rapide en PostgreSQL |
| FastAPI + WebSocket | Backend temps réel asynchrone |
| React / Vite | Interface caisse + admin |

---

## Prérequis

| Outil | Version minimale | Vérification |
|---|---|---|
| Python | 3.11 | `python --version` |
| Node.js | 18 ou 22+ | `node --version` |
| Docker Desktop | Dernière | doit être **lancé** |

---

## Démarrage — 3 étapes

### Étape 1 — Base de données (Docker)

```powershell
docker compose -f docker-compose.db.yml up -d
```

Attendre ~10 secondes que le conteneur soit **healthy** :

```powershell
docker ps
# STATUS doit afficher "(healthy)"
```

> **Première installation** : le script `db/init.sql` crée automatiquement toutes les tables
> (produits, embeddings, factures, stock_movements, utilisateurs).
>
> **Base de données existante** (déjà utilisée) : exécuter la migration une seule fois :
> ```powershell
> Get-Content db\add_stock_movements.sql | docker exec -i automaticcheck_db psql -U foodlink -d foodlink_db
> ```

---

### Étape 2 — Backend FastAPI

Double-cliquer sur **`start_backend.bat`** — ou en PowerShell :

```powershell
.\start_backend.bat
```

Au **premier lancement**, le script installe les dépendances Python
(dont `ultralytics` pour YOLO, `torch` et `torchvision` pour EfficientNet-B4).

Le backend est prêt quand le terminal affiche :

```
✅ EfficientNet-B4 prêt (embeddings 1792-dim)
✅ YOLO chargé : best_caisse.pt
INFO: Application startup complete.
```

Swagger interactif : http://localhost:8000/docs

---

### Étape 3 — Frontend React

Double-cliquer sur **`start_frontend.bat`** — ou en PowerShell :

```powershell
.\start_frontend.bat
```

Application disponible sur : **http://localhost:3000**

---

## Connexion admin

| Champ | Valeur |
|---|---|
| Identifiant | `admin` |
| Mot de passe | `admin123` |

---

## Pipeline de détection (multi-produit, temps réel)

```
Webcam (640x480)
      |
      v  WebSocket — frame JPEG base64
+-----------------------------------------------+
|  YOLO11n (best_caisse.pt / yolo11n.pt)        |
|  -> N boites englobantes (conf >= 0.18)        |
|  -> Exclusion : personnes, zones trop petites  |
+-----------------------------------------------+
      |  N regions (x1,y1,x2,y2)
      v
+-----------------------------------------------+
|  EfficientNet-B4 (par region)                 |
|  -> Embedding 1792-dim L2-normalise            |
+-----------------------------------------------+
      |  N vecteurs
      v
+-----------------------------------------------+
|  pgvector HNSW cosinus                        |
|  -> Produit le plus proche (seuil >= 0.60)    |
|  -> Dedoublonnage (meilleure confiance)       |
+-----------------------------------------------+
      |  Liste produits identifies
      v
+-----------------------------------------------+
|  Frontend React                               |
|  -> 3 frames consecutives confirmees          |
|  -> Ajout automatique au panier               |
|  -> Produit disparu 25 frames -> reset        |
|     (peut etre repassé et re-ajoute)          |
+-----------------------------------------------+
```

**Fallback automatique** : si YOLO ne voit aucun objet (fond vide), le système
bascule sur un crop central unique — aucune perte de detection.

---

## Gestion des produits

### Ajouter un produit

1. **Admin → Ajouter un produit**
2. Remplir nom, prix, categorie, stock initial
3. Prendre les photos avec la webcam  
   _(5 a 10 photos, angles et lumières variés = meilleure précision)_
4. Cliquer **"Envoyer à l'entraînement"**  
   → Retour immediat, l'entraînement EfficientNet se fait **en arriere-plan**

### Suivi de l'entraînement

Dans **Admin → Produits**, chaque carte affiche un badge temps réel :

| Badge | Signification |
|---|---|
| Ambre — En attente | Job en file d'attente |
| Bleu — En cours... | EfficientNet-B4 traite les images |
| Vert — Terminé ✓ | Produit prêt pour la detection |
| Rouge — Erreur | Voir les logs du backend |

---

## Gestion du stock

Accessible via **Admin → Stock** (barre de navigation) ou le Dashboard (carte Alertes Stock).

| Fonctionnalité | Detail |
|---|---|
| Vue inventaire | Tableau complet avec niveau de stock colore (vert/orange/rouge) |
| Alertes | Produits avec stock <= 5 (configurable : `LOW_STOCK_THRESHOLD`) |
| Ajustement | Reapprovisionnement (+) ou correction manuelle (+/-) avec note |
| Historique | Tous les mouvements : ventes, ajustements, reappros |
| Decrements auto | Chaque facture creee decremente le stock automatiquement |

---

## Variables d'environnement (optionnelles)

Créer un fichier `.env` à la racine pour surcharger les valeurs par defaut :

```env
# Seuil stock faible (defaut : 5 unites)
LOW_STOCK_THRESHOLD=5

# Seuil de similarite cosinus pour la reconnaissance (defaut : 0.60)
# Augmenter si trop de faux positifs, diminuer si produits mal reconnus
SIMILARITY_THRESHOLD=0.60
```

---

## Structure du projet

```
automaticCHECK/
+-- best_caisse.pt           <- Modele YOLO principal (detection de regions)
+-- yolo11n.pt               <- Modele YOLO fallback (COCO general)
+-- start_backend.bat        <- Lancer le backend
+-- start_frontend.bat       <- Lancer le frontend
+-- docker-compose.db.yml    <- Base PostgreSQL + pgvector
|
+-- backend/
|   +-- app/
|   |   +-- api/
|   |   |   +-- detection.py    <- WebSocket multi-produit (YOLO + EfficientNet)
|   |   |   +-- products.py     <- CRUD produits + file d'entraînement
|   |   |   +-- stock.py        <- Gestion complete des stocks
|   |   |   +-- invoices.py     <- Factures + decrements stock auto
|   |   |   +-- auth.py         <- JWT login
|   |   +-- models/
|   |   |   +-- product.py      <- Product + ProductEmbedding
|   |   |   +-- stock.py        <- StockMovement
|   |   |   +-- invoice.py      <- Invoice + InvoiceItem
|   |   |   +-- user.py         <- User
|   |   +-- services/
|   |   |   +-- ai_service.py         <- YOLO (detect_regions) + EfficientNet-B4
|   |   |   +-- training_queue.py     <- File d'attente async entraînement
|   |   |   +-- pdf_service.py        <- Generation PDF factures
|   |   +-- config.py       <- Variables d'env
|   |   +-- database.py     <- Connexion async PostgreSQL
|   |   +-- main.py         <- Lifespan : init IA + worker
|   +-- requirements.txt    <- Dependances Python
|   +-- uploads/            <- Images produits
|
+-- frontend/
|   +-- src/
|   |   +-- components/
|   |   |   +-- CameraFeed.jsx    <- WebSocket + frame annotee
|   |   +-- pages/
|   |   |   +-- Checkout.jsx      <- Caisse (accumulation panier intelligente)
|   |   |   +-- AdminProducts.jsx <- Produits + badges entraînement live
|   |   |   +-- AddProduct.jsx    <- Formulaire + photos + entraînement
|   |   |   +-- StockManagement.jsx <- Inventaire + alertes + historique
|   |   +-- services/api.js       <- Client Axios centralise
|
+-- db/
    +-- init.sql               <- Schema complet (nouvelle installation)
    +-- add_stock_movements.sql <- Migration (base existante uniquement)
```

---

## Dépannage

### YOLO non chargé au démarrage
```powershell
cd backend
.\.venv\Scripts\activate
pip install ultralytics
```
Redemarrer le backend. Si `yolo11n.pt` est absent, il sera téléchargé automatiquement
au premier lancement (~6 Mo).

### Produit non détecté / mauvaise identification
- Ajouter plus de photos (10+ recommandé)
- Varier les angles, distances et conditions de lumière
- Vérifier que le produit est visible (taille > 2% de l'écran)
- Diminuer `SIMILARITY_THRESHOLD` dans `.env` si les seuils sont trop stricts

### Detection lente (CPU, sans GPU)
Performances attendues sur CPU :
- YOLO11n : 15–20 ms / frame
- EfficientNet-B4 par objet : 25–30 ms / objet
- 3 produits visibles : ~90 ms = ~11 fps (confortable pour la caisse)

Pour accélérer sur CPU, réduire la résolution YOLO dans `ai_service.py` :
```python
# Changer imgsz=640 en imgsz=416
results = self.yolo_model(frame, conf=0.18, verbose=False, imgsz=416)
```

### La caméra ne s'ouvre pas
- Autoriser l'accès caméra dans le navigateur (cliquer sur l'icone cadenas)
- Essayer Firefox si Chrome bloque sur localhost

### Arrêter tout
```powershell
docker compose -f docker-compose.db.yml down
# Fermer les fenetres backend et frontend
```

### Repartir de zero (tout effacer)
```powershell
docker compose -f docker-compose.db.yml down -v
docker compose -f docker-compose.db.yml up -d
```

---

## Workflow complet (de zero a caisse operationnelle)

```
1.  docker compose -f docker-compose.db.yml up -d   <- DB
2.  .\start_backend.bat                             <- API + IA
3.  .\start_frontend.bat                            <- Interface
4.  http://localhost:3000 -> Login admin / admin123
5.  Admin -> Ajouter produit -> Photos -> Envoyer a l'entrainement
    (repeter pour chaque produit)
6.  Attendre badge "Termine" dans Admin -> Produits
7.  Mode Caisse -> Demarrer la camera
    -> Poser les produits devant la camera
    -> Les boites colorees s'affichent autour de chaque produit
    -> Le panier se remplit automatiquement apres 3 detections confirmees
    -> Generer la facture -> Confirmer le paiement
```
