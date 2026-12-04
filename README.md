# BudgetForge

Application de gestion de budget IT (FastAPI · PostgreSQL · React) conteneurisée.

```bash
cp .env.example .env     # puis renseigner les secrets
docker compose up --build -d
```

Interface : http://localhost:8080 — API & Swagger : http://localhost:8080/api/docs

- Guide utilisateur : [docs/GUIDE_UTILISATEUR.md](docs/GUIDE_UTILISATEUR.md)
- Dossier technique : [docs/DOSSIER_TECHNIQUE.md](docs/DOSSIER_TECHNIQUE.md)
- Tests : `make test` · Données de démo : `SEED_DEMO=true` dans `.env`
