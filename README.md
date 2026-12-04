<div align="center">

# BudgetForge

**Pilotez votre budget IT de l'enveloppe à la facture — en HT, TVA et TTC.**

Application web conteneurisée de gestion budgétaire : hiérarchie à 3 niveaux, suivi des dépenses et justificatifs PDF, dashboard de pilotage, exports et API de lecture pour vos applications tierces.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/tests-54%20passed-2EA44F)
![License](https://img.shields.io/badge/license-see%20LICENSE-blue)

[Démarrage rapide](#-démarrage-rapide) ·
[Fonctionnalités](#-fonctionnalités) ·
[Architecture](#-architecture) ·
[API externe](#-api-externe) ·
[Documentation](#-documentation) ·
[Tests](#-tests)

</div>

---

## ✨ Fonctionnalités

| | |
|---|---|
| **Budget à 3 niveaux** | Budget global › catégories › pôles de dépense, par année civile. Les enveloppes se saisissent *uniquement* sur les pôles ; catégories et total sont calculés (agrégation ascendante stricte). |
| **Clonage d'année** | Reconduisez l'arborescence de N-1 (avec ou sans montants), puis ajoutez, renommez ou désactivez des pôles sans impacter les autres années. |
| **Dépenses & TVA** | Statuts *Prévisionnel / Engagé / Facturé*, TVA automatique (20 %, 10 %, 5,5 %, 0 % ou taux libre), ajustement d'arrondi facture, calculs en `Decimal` — jamais de `float`. |
| **Justificatifs PDF** | Upload multiple, validation MIME + signature, renommage UUID, empreinte SHA-256, détection de doublons, aperçu et téléchargement. |
| **Dashboard** | KPIs (alloué, engagé, facturé, reste à engager, reste à payer, taux de consommation), bascule HT/TTC, graphiques, jauges par pôle, alertes de dépassement et de factures sans justificatif. |
| **Exports** | PDF mis en page (WeasyPrint, pagination « Page X / Y »), XLSX multi-onglets, CSV UTF-8 `;`. Périmètre global, catégorie ou pôle. |
| **Sécurité & accès** | Mots de passe Argon2id, JWT, rôles `ADMIN_GESTIONNAIRE` / `LECTEUR`, clés API hachées et révocables. |
| **API externe** | Endpoints `GET` en lecture seule protégés par `X-API-Key`, documentés en OpenAPI. |

## 🚀 Démarrage rapide

Prérequis : Docker et Docker Compose v2.

```bash
git clone https://github.com/philogone/budgetforge && cd budgetforge
cp .env.example .env          # renseigner POSTGRES_PASSWORD, SECRET_KEY, FIRST_ADMIN_PASSWORD
docker compose up --build -d
```

| | |
|---|---|
| Interface | http://localhost:8080 |
| API & Swagger | http://localhost:8080/api/docs |
| Compte initial | `FIRST_ADMIN_EMAIL` / `FIRST_ADMIN_PASSWORD` (définis dans `.env`) |

Pour explorer avec des données fictives, mettez `SEED_DEMO=true` dans `.env` avant le premier démarrage (année 2026 pré-remplie).

> ⚠️ En production : secrets forts, `SEED_DEMO=false`, mot de passe admin changé après la première connexion, et un terminateur TLS devant le reverse-proxy.

## 🏗 Architecture

```
Navigateur / clients API
        │
   reverse-proxy (nginx)  ──  seul service publié (HTTP_PORT)
     ├── /api/*  ──▶  backend (FastAPI)  ──▶  db (PostgreSQL 16)  [volume pgdata]
     │                      └──▶ justificatifs [volume pdfdata]
     └── /*      ──▶  frontend (React/Vite, servi par nginx)
```

| Couche | Technologies |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0 async, Alembic, Pydantic v2 |
| Données | PostgreSQL 16, `NUMERIC(12,2)` pour tous les montants |
| Documents | WeasyPrint + Jinja2 (PDF), openpyxl (XLSX), `csv` (CSV) |
| Frontend | TypeScript, React 18, Vite, Tailwind CSS, Recharts |
| Déploiement | Docker Compose : `db`, `backend`, `frontend`, `reverse-proxy` |

## 🔌 API externe

Lecture seule, authentification par clé générée depuis *Administration › Clés API*.

```bash
curl -H "X-API-Key: bf_xxxxxxxx" http://localhost:8080/api/v1/external/budgets/2026
curl -H "X-API-Key: bf_xxxxxxxx" "http://localhost:8080/api/v1/external/budgets/2026/expenses?status=FACTURE"
```

Détails et exemples de réponse : [Dossier technique](docs/DOSSIER_TECHNIQUE.md#8-api-externe-en-lecture-seule).

## 🧪 Tests

```bash
make test     # base PostgreSQL éphémère + suite Pytest (54 tests) dans Docker
```

La suite rejoue les migrations Alembic sur une base vierge puis couvre agrégation, calculs HT/TVA/TTC, upload PDF, rôles, API externe, dashboard et exports.

## 📚 Documentation

- 👤 [Guide utilisateur](docs/GUIDE_UTILISATEUR.md) — années, catégories et pôles, dépenses, TVA, PDF, dashboard, exports.
- 🛠 [Dossier technique](docs/DOSSIER_TECHNIQUE.md) — architecture, variables d'environnement, déploiement, migrations, sauvegarde/restauration, API.

## 📁 Structure

```
backend/    API FastAPI, migrations Alembic, tests Pytest
frontend/   Interface React + Vite + Tailwind
nginx/      Configuration du reverse-proxy
docs/       Documentation utilisateur et technique
docker-compose.yml · .env.example · Makefile
```

## 📄 Licence

Voir le fichier [LICENSE](LICENSE).
