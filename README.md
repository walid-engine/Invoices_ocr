# Invoices OCR (Django + Mistral + Docker)

## Prérequis (option 1: local Windows)
- Python 3.10+
- Tesseract OCR (PATH)
- Poppler (PATH)

## Installation locale
```powershell
cd D:\invoices
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r requirements.txt
# (optionnel) clé Mistral
$env:MISTRAL_API_KEY='VotreCleIci'
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py runserver 127.0.0.1:8000
```
- App: `http://127.0.0.1:8000/`
- Admin: `http://127.0.0.1:8000/admin/`

## Variables d'environnement
Créez `.env` (pour Docker) ou exportez dans votre shell:
```
DJANGO_SECRET_KEY=change-me
DJANGO_DEBUG=0
ALLOWED_HOSTS=127.0.0.1,localhost
MISTRAL_API_KEY=
MISTRAL_VISION_MODEL=pixtral-large-latest
```

## Docker (recommandé)
```powershell
cd D:\invoices
# Créez .env (voir section ci-dessus)
docker compose build
docker compose up -d
```
- Frontend (Nginx): `http://localhost:8080/`

## Utilisation
- Glissez un PDF/JPG/PNG sur la page d'accueil.
- L'OCR utilise Mistral si `MISTRAL_API_KEY` est défini, sinon Tesseract local.
- Export XLSX disponible sur la page liste/détail.

## Structure
- Backend: `invoices_project/`, `invoices_app/`
- Services: `invoices_app/services/` (ocr, mistral_ocr, parser, summarizer, exporter)
- Frontend: `templates/invoices_app/`, `static/invoices_app/`
- Docker: `docker/`, `docker-compose.yml`
