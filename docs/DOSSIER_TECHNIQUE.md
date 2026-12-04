# BudgetForge — Dossier technique d'exploitation

## 1. Architecture

```
            ┌────────────────────────── réseau Docker ──────────────────────────┐
Navigateur ─┼─▶ reverse-proxy (nginx :80 → HTTP_PORT)                             │
 / clients  │       ├─ /api/*  ─▶ backend  (FastAPI + Uvicorn :8000) ─▶ db (PostgreSQL 16)
 API        │       └─ /*      ─▶ frontend (nginx statique, SPA React)            │
            │                       backend ─▶ volume pdfdata (/data/pdfs)        │
            └─────────────────────────────────────────────────────────────────────┘
```

| Service | Image / build | Rôle | Persistance |
|---|---|---|---|
| `db` | `postgres:16-alpine` | Base de données | volume `pgdata` |
| `backend` | `./backend` (Python 3.12) | API REST, migrations Alembic au démarrage, exports (WeasyPrint, openpyxl, csv) | volume `pdfdata` (justificatifs) |
| `frontend` | `./frontend` (build Vite → nginx) | Interface React 18 / TypeScript / Tailwind / Recharts | — |
| `reverse-proxy` | `nginx:1.27-alpine` | Point d'entrée unique ; seul service publié | — |

Seul `reverse-proxy` expose un port sur l'hôte. `db`, `backend` et `frontend` restent internes.

**Choix structurants**
- Tous les montants : `NUMERIC(12, 2)` en base, `Decimal` en Python, chaînes décimales dans le JSON — aucun `float`. TVA arrondie `ROUND_HALF_UP`.
- Agrégation **Bottom-Up** : seules les enveloppes des sous-catégories sont stockées ; catégories et budget global sont recalculés à chaque lecture (`app/services/aggregation.py`).
- Mots de passe : Argon2id. Jetons : JWT HS256. Clés API : stockées sous forme d'empreinte SHA-256 (clé en clair affichée une seule fois).
- Justificatifs : nom de stockage = UUID, validation du MIME `application/pdf` **et** de la signature `%PDF-`, taille limitée, SHA-256 pour la détection de doublons.

## 2. Prérequis

- Docker ≥ 24 et Docker Compose v2 ; ~1,5 Go d'espace disque pour les images.
- Aucune autre dépendance sur l'hôte (WeasyPrint et ses bibliothèques sont dans l'image backend).

## 3. Déploiement

```bash
git clone https://github.com/philogone/budgetforge && cd budgetforge
cp .env.example .env
# éditer .env : POSTGRES_PASSWORD, SECRET_KEY, FIRST_ADMIN_PASSWORD (obligatoire en production)
docker compose up --build -d
docker compose ps          # attendre backend « healthy »
```

L'application répond sur `http://<hôte>:${HTTP_PORT}` (8080 par défaut). Au premier démarrage :
1. PostgreSQL s'initialise ; `backend` attend qu'il soit « healthy » ;
2. `alembic upgrade head` applique les migrations ;
3. si aucun utilisateur n'existe, le compte `FIRST_ADMIN_EMAIL` / `FIRST_ADMIN_PASSWORD` est créé (rôle gestionnaire) ;
4. si `SEED_DEMO=true`, l'année 2026 de démonstration est chargée (idempotent).

Générer un secret : `openssl rand -hex 48`. **Changez le mot de passe admin après la première connexion**, et mettez `SEED_DEMO=false` en production.

> HTTPS : le dépôt expose du HTTP simple. En production, placez devant `reverse-proxy` un terminateur TLS (Traefik, Caddy, nginx de l'hôte, load balancer…) ou ajoutez vos certificats dans `nginx/default.conf`.

Mise à jour : `git pull && docker compose up --build -d` (les migrations sont rejouées automatiquement, les volumes sont conservés).

Arrêt : `docker compose down` (conserve les données) — **`docker compose down -v` supprime les volumes : ne jamais l'utiliser sans sauvegarde.**

## 4. Variables d'environnement (`.env`)

| Variable | Défaut | Description |
|---|---|---|
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `budgetforge` / `budgetforge` / *à définir* | Base PostgreSQL. Utilisées par `db` et pour construire `DATABASE_URL`. |
| `SECRET_KEY` | *à définir* | Clé de signature des JWT (≥ 32 caractères aléatoires). La changer déconnecte tous les utilisateurs. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | Durée de validité d'une session. |
| `MAX_UPLOAD_MB` | `10` | Taille maximale d'un justificatif PDF. (nginx accepte jusqu'à 50 Mo : `client_max_body_size`.) |
| `PDF_STORAGE_DIR` | `/data/pdfs` | Dossier de stockage (monté sur le volume `pdfdata`). |
| `FIRST_ADMIN_EMAIL` / `FIRST_ADMIN_PASSWORD` | `admin@example.com` / *à définir* | Compte créé si la table des utilisateurs est vide. |
| `SEED_DEMO` | `false` | Charge le jeu de démonstration au démarrage. |
| `HTTP_PORT` | `8080` | Port publié sur l'hôte. |

## 5. Migrations Alembic

Elles s'exécutent automatiquement au démarrage du `backend` (`alembic upgrade head`). Commandes manuelles :

```bash
docker compose exec backend alembic current                 # révision courante
docker compose exec backend alembic history
docker compose exec backend alembic upgrade head
docker compose exec backend alembic downgrade -1            # retour arrière (sauvegarde avant !)
docker compose exec backend alembic revision -m "ajout x"   # nouvelle migration (écrite à la main, dans le conteneur)
```

La migration `0001_initial` crée le schéma complet. Après ajout d'un modèle, créez la révision, copiez-la depuis le conteneur (`docker compose cp`) ou développez en local, puis reconstruisez l'image.

## 6. Sauvegarde et restauration

Deux éléments forment l'état de l'application et **doivent être sauvegardés ensemble** : la base PostgreSQL et le volume des PDF.

### Sauvegarde

```bash
mkdir -p backups && STAMP=$(date +%Y%m%d_%H%M%S)

# 1. Base (format custom, compressé)
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > backups/db_$STAMP.dump

# 2. Volume des justificatifs
docker compose run --rm --no-deps -v "$(pwd)/backups:/backup" backend \
  tar czf /backup/pdfs_$STAMP.tar.gz -C /data/pdfs .
```

À planifier (cron / tâche planifiée) et à copier hors du serveur. Conservez une rotation (ex. 30 jours).

### Restauration

```bash
docker compose stop backend frontend reverse-proxy          # laisser db démarrée

# 1. Base : recréer puis restaurer
docker compose exec -T db sh -c 'dropdb -U "$POSTGRES_USER" --if-exists "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner' < backups/db_<STAMP>.dump

# 2. Justificatifs
docker compose run --rm --no-deps -v "$(pwd)/backups:/backup" backend \
  sh -c 'rm -rf /data/pdfs/* && tar xzf /backup/pdfs_<STAMP>.tar.gz -C /data/pdfs'

docker compose up -d
```

Vérifiez ensuite : connexion, dashboard, ouverture d'un PDF. Une dépense dont le fichier est absent du volume répond `410` au téléchargement — signe d'une base et d'un volume issus de sauvegardes de dates différentes.

> Testez la procédure de restauration sur un environnement de recette avant d'en avoir besoin.

## 7. Supervision et exploitation

- **Santé** : `GET /api/health` (vérifie la connexion à la base) ; healthcheck Docker sur `db` et `backend`.
- **Logs** : `docker compose logs -f backend` (accès HTTP et erreurs applicatives).
- **Ressources** : l'export PDF est exécuté dans un thread (WeasyPrint est CPU-bound) ; prévoir ≥ 512 Mo de RAM pour le backend.
- **Mot de passe oublié** : un gestionnaire le réinitialise dans *Administration*. Si tous les gestionnaires sont bloqués, créer un nouvel admin directement en base ou vider `users` puis redémarrer le backend (le compte `FIRST_ADMIN_*` est recréé).

## 8. API externe en lecture seule

Destinée aux applications tierces. Authentification par en-tête `X-API-Key` ; uniquement des `GET`.

1. Dans l'interface : **Administration → Clés API → Générer une clé** (affichée une seule fois ; seule son empreinte est conservée). La révocation est immédiate.
2. Documentation interactive OpenAPI : `http://<hôte>:8080/api/docs` (schéma : `/api/openapi.json`).

Les montants sont renvoyés en **chaînes décimales** (ex. `"1234.50"`) pour éviter toute erreur d'arrondi flottant.

### Synthèse d'une année

```bash
curl -H "X-API-Key: bf_xxxxxxxx" http://localhost:8080/api/v1/external/budgets/2026
```

Réponse (extrait) :

```json
{
  "year": 2026,
  "total": {
    "name": "2026", "level": 1,
    "allocated": "267000.00",
    "forecast": {"ht": "8000.00", "tva": "1600.00", "ttc": "9600.00"},
    "engaged":  {"ht": "175900.00", "tva": "34722.50", "ttc": "210622.50"},
    "invoiced": {"ht": "128300.00", "tva": "25420.00", "ttc": "153720.00"},
    "remaining_to_commit": {"ht": "91100.00", "ttc": "56377.50"},
    "remaining_to_pay": {"ht": "47600.00", "tva": "9302.50", "ttc": "56902.50"},
    "consumption_rate": {"ht": "48.05", "ttc": "57.57"},
    "children": [ { "name": "Infrastructure", "level": 2, "children": [ { "name": "Cloud AWS", "level": 3 } ] } ]
  }
}
```

Chaque nœud (global → catégorie → sous-catégorie) porte les mêmes champs : `allocated`, `forecast`, `engaged`, `invoiced` (HT/TVA/TTC), `remaining_to_commit`, `remaining_to_pay`, `consumption_rate`. *Engagé* = commandes validées + facturé ; *reste à engager* = alloué − engagé ; *reste à payer* = engagé − facturé.

### Liste des dépenses (filtrable)

```bash
# toutes les dépenses
curl -H "X-API-Key: $KEY" "http://localhost:8080/api/v1/external/budgets/2026/expenses"
# filtrées : catégorie, sous-catégorie (identifiants issus de la synthèse), statut
curl -H "X-API-Key: $KEY" "http://localhost:8080/api/v1/external/budgets/2026/expenses?category_id=1&status=FACTURE"
curl -H "X-API-Key: $KEY" "http://localhost:8080/api/v1/external/budgets/2026/expenses?subcategory_id=3"
```

Statuts : `PREVISIONNEL`, `ENGAGE`, `FACTURE`. Codes d'erreur : `401` clé absente/invalide/révoquée, `404` année inconnue, `405` toute méthode autre que `GET`.

### Authentification interne (JWT)

```bash
TOKEN=$(curl -s -X POST http://localhost:8080/api/auth/login \
  -d "username=admin@example.com&password=***" | jq -r .access_token)
curl -H "Authorization: Bearer $TOKEN" http://localhost:8080/api/dashboard/2026?basis=ttc
```

## 9. Développement et tests

```bash
make test        # lance PostgreSQL de test + la suite Pytest dans un conteneur
make up          # docker compose up --build -d
make seed        # charge les données de démonstration dans la stack en cours
```

La suite (`backend/tests/`, 54 tests) rejoue d'abord les migrations Alembic sur une base PostgreSQL vierge, puis couvre : calculs HT/TVA/TTC (arrondis, tolérance), agrégation ascendante (pure et bout en bout), clonage d'année, upload PDF (MIME, signature, taille, doublons, atomicité, nommage UUID), API externe (clé, hachage, révocation, lecture seule, filtres), rôles, dashboard, exports CSV/XLSX/PDF (pagination « Page X / Y » vérifiée).

Développement du frontend : `cd frontend && npm install && npm run dev` (proxy `/api` → `http://localhost:8000`).

## 10. Structure du dépôt

```
backend/    FastAPI (app/), migrations (alembic/), tests (tests/), Dockerfile
frontend/   React + Vite + Tailwind, Dockerfile, nginx.conf (SPA)
nginx/      configuration du reverse-proxy
docs/       GUIDE_UTILISATEUR.md, DOSSIER_TECHNIQUE.md
docker-compose.yml       stack de production
docker-compose.test.yml  base + exécution des tests
.env.example, Makefile
```

## 11. Hypothèses métier à connaître

- *Engagé* inclut le *facturé* ; le *prévisionnel* est exclu de tous les KPIs.
- L'enveloppe d'un pôle désactivé (ou d'une catégorie désactivée) compte pour 0 dans les totaux ; ses dépenses restent comptabilisées.
- L'enveloppe est un montant unique : le dashboard la compare au HT ou au TTC selon la bascule.
- La date d'une dépense doit appartenir à l'année budgétaire de son pôle.
- La TVA saisie manuellement ne peut s'écarter de la TVA calculée de plus de 1 € (`vat_rounding_tolerance`, `app/config.py`).
