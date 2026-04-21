# automaticCHECK — Démarrage rapide

**Prérequis communs : avoir Docker et Node.js installés.**

---

## LINUX

### 1. Cloner / ouvrir le projet

```bash
cd /chemin/vers/automaticCHECK
```

### 2. Démarrer la base de données

```bash
docker compose -f docker-compose.db.yml up -d
```

> Attend ~10 secondes le temps que PostgreSQL soit prêt.

### 3. Installer les dépendances Python

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 4. Lancer le backend

```bash
export DATABASE_URL=postgresql+asyncpg://foodlink:foodlink_secure_2024@localhost:5432/foodlink_db
export UPLOAD_DIR=$(pwd)/uploads
export SECRET_KEY=foodlink-super-secret-key-change-in-production-2024
export DEFAULT_ADMIN_USERNAME=admin
export DEFAULT_ADMIN_PASSWORD=admin123
export EMBEDDING_DIM=1792
export SIMILARITY_THRESHOLD=0.50

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 5. Lancer le frontend (nouveau terminal)

```bash
cd frontend
npm install
npm start
```

### 6. Ouvrir l'application

```
http://localhost:3000
```

Identifiants par défaut : **admin / admin123**

---

## WINDOWS

### 1. Ouvrir le projet

Ouvre un terminal PowerShell dans le dossier du projet.

### 2. Démarrer la base de données

```powershell
docker compose -f docker-compose.db.yml up -d
```

> Attend ~10 secondes.

### 3. Installer les dépendances Python

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Lancer le backend

Double-clique sur **`start_backend.bat`**

ou dans PowerShell :

```powershell
$env:DATABASE_URL="postgresql+asyncpg://foodlink:foodlink_secure_2024@localhost:5432/foodlink_db"
$env:UPLOAD_DIR="$PWD\uploads"
$env:SECRET_KEY="foodlink-super-secret-key-change-in-production-2024"
$env:DEFAULT_ADMIN_USERNAME="admin"
$env:DEFAULT_ADMIN_PASSWORD="admin123"
$env:EMBEDDING_DIM="1792"
$env:SIMILARITY_THRESHOLD="0.50"

python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 5. Lancer le frontend (nouveau terminal)

Double-clique sur **`start_frontend.bat`**

ou dans PowerShell :

```powershell
cd frontend
npm install
npm start
```

### 6. Ouvrir l'application

```
http://localhost:3000
```

Identifiants par défaut : **admin / admin123**

---

## Arrêter proprement

```bash
# Arrêter la base de données Docker
docker compose -f docker-compose.db.yml down
```

---

## En cas de problème

| Problème | Solution |
|---|---|
| Port 5432 déjà utilisé | `docker ps` puis `docker stop <id>` |
| Port 8000 déjà utilisé | `uvicorn ... --port 8001` |
| Port 3000 déjà utilisé | `npm start -- --port 3001` |
| Erreur pip torch | Installe d'abord : `pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu` |
