# Contexte et Rôle
Tu es un Architecte Logiciel et Développeur Fullstack Senior. Ta mission est de concevoir, coder, tester et documenter une application complète de gestion de budget IT conteneurisée, prête pour la production.

# Stack Technique Imposée
- **Backend :** Python 3.12+, FastAPI, SQLAlchemy 2.0 (async), Alembic (migrations), Pydantic v2.
- **Base de données :** PostgreSQL 16 (utilisation stricte du type `NUMERIC(12, 2)` pour tous les montants financiers — interdiction absolue des `FLOAT`).
- **Génération de PDF :** `WeasyPrint` (rendu HTML/CSS via templates Jinja2).
- **Exports Tableurs :** `openpyxl` (XLSX multi-onglets formaté) et module `csv` natif (CSV UTF-8 avec séparateur `;`).
- **Frontend :** TypeScript, React 18+ (ou Vue 3) avec Vite, Tailwind CSS, et une bibliothèque de graphiques légère (ex: Recharts ou Chart.js).
- **Conteneurisation :** Docker & Docker Compose multi-services (`db`, `backend`, `frontend`, `reverse-proxy` Nginx), volumes persistants pour PostgreSQL et les factures PDF.

# Architecture Fonctionnelle et Règles Métier Strictes

## 1. Gestion des Exercices et Hiérarchie Budgétaire (3 Niveaux)
- L'application gère les budgets par **année civile** (ex: 2025, 2026).
- Structure hiérarchique stricte :
  1. **Budget Annuel Global** (niveau 1)
  2. **Catégorie Principale** (niveau 2 — ex: *Infrastructure, Licences & SaaS, Télécoms, Prestations, Matériel*)
  3. **Sous-catégorie / Pôle de dépense** (niveau 3 — ex: *Cloud AWS, Sauvegardes, Hébergement* sous *Infrastructure*)
- **Règle d'agrégation (Bottom-Up strict) :**
  - Les enveloppes budgétaires allouées sont saisies uniquement au niveau des **sous-catégories / pôles**.
  - Le total d'une **Catégorie Principale** est toujours calculé dynamiquement comme la somme exacte de ses sous-catégories.
  - Le **Budget Annuel Global** est toujours calculé dynamiquement comme la somme exacte de toutes les catégories principales de l'année (aucune saisie manuelle possible au niveau global ou catégorie).
- **Référentiel et exceptions :** Possibilité de cloner l'arborescence (catégories + sous-catégories, avec ou sans reconduction des montants) d'une année N-1 vers une année N, tout en permettant d'ajouter, renommer ou désactiver des catégories/pôles spécifiques sur une année donnée sans impacter les autres années.

## 2. Gestion des Dépenses, TVA et Factures PDF
- Chaque dépense est rattachée à une **sous-catégorie / pôle** d'une année civile donnée.
- Champs d'une dépense :
  - Libellé, fournisseur, date de dépense, numéro de facture, commentaire.
  - Statut : `PREVISIONNEL` (budgété), `ENGAGE` (commande validée), `FACTURE` (payé/facturé).
  - Montants en **Euros (€)** : `montant_ht`, `taux_tva` (choix parmi `20.00%`, `10.00%`, `5.50%`, `0.00%` ou saisie libre), `montant_tva` (calculé automatiquement, modifiable en cas d'arrondi facture), `montant_ttc` (`montant_ht + montant_tva`).
- **Import de justificatif PDF :**
  - Upload d'un ou plusieurs fichiers `.pdf` par dépense (validation stricte du MIME-type `application/pdf`, limite de taille configurable).
  - Stockage sur volume persistant avec renommage sécurisé (UUID), calcul d'empreinte SHA-256 (détection de doublons) et prévisualisation/téléchargement depuis l'interface.

## 3. Dashboard de Pilotage
- Sélecteur d'année civile et bascule d'affichage **HT / TTC** sur l'ensemble du dashboard (avec affichage récapitulatif de la TVA totale).
- KPIs globaux : Budget Alloué, Budget Engagé, Budget Facturé (Consommé), Reste à Engager, Reste à Payer, Taux de consommation (%).
- Visualisations :
  - Répartition du budget par Catégorie Principale (graphique + tableau dépliable affichant les sous-catégories et leurs jauges de consommation).
  - Évolution mensuelle des dépenses engagées vs facturées sur l'année.
  - Indicateurs d'alerte (dépassement de sous-catégorie ou dépenses facturées sans justificatif PDF rattaché).

## 4. Authentification et API Interne en Lecture Seule
- **Authentification utilisateurs (sans SSO) :** Gestion locale avec mots de passe hachés (`Argon2id` ou `bcrypt`), tokens JWT, et 2 rôles :
  - `ADMIN_GESTIONNAIRE` : droits complets (CRUD budgets, catégories, dépenses, upload PDF, gestion des utilisateurs et des clés API).
  - `LECTEUR` : consultation du dashboard, des dépenses, des PDF et génération d'exports.
- **API de lecture pour applications tierces (`/api/v1/external/...`) :**
  - Authentification par **API Key** dédiée (header `X-API-Key`), générable et révocable depuis l'interface d'administration (stockée hachée en base).
  - Endpoints strictement en lecture seule (`GET`) :
    - `GET /api/v1/external/budgets/{year}` : synthèse globale + détail par catégorie et sous-catégorie (HT, TVA, TTC, alloué, engagé, facturé, reste).
    - `GET /api/v1/external/budgets/{year}/expenses` : liste filtrable des dépenses (par catégorie, sous-catégorie, statut).
  - Documentation OpenAPI / Swagger activée et claire.

## 5. Exports (PDF via WeasyPrint & Tableurs)
- **Export PDF (WeasyPrint) :**
  - Export du **Budget Global Annuel** (page de garde, KPIs HT/TVA/TTC, synthèse par catégories, détail par sous-catégories).
  - Export ciblé par **Catégorie Principale** ou par **Sous-catégorie / Pôle** (incluant la liste détaillée des dépenses et la présence des justificatifs).
  - Mise en page soignée en CSS `@page` (en-têtes, pieds de page avec numérotation `Page X / Y`, tableaux propres sans coupure de ligne).
- **Export Tableur (`XLSX` et `CSV`) :**
  - Export global ou filtré par catégorie/pôle reprenant toutes les colonnes (`Année`, `Catégorie`, `Sous-catégorie`, `Fournisseur`, `Libellé`, `Statut`, `Date`, `N° Facture`, `Montant HT`, `Taux TVA`, `Montant TVA`, `Montant TTC`, `Justificatif PDF Oui/Non`).

# Livrables Attendus dans le Dépôt
Organise le projet proprement (`backend/`, `frontend/`, `docs/`, `docker-compose.yml`, `.env.example`, `Makefile`) et fournis :
1. **Le code complet et fonctionnel** avec un jeu de données de démonstration (script `seed.py` optionnel pour tester immédiatement l'application).
2. **Des tests automatisés** (Pytest) couvrant au minimum : les règles d'agrégation ascendante, les calculs HT/TVA/TTC, l'upload PDF et les endpoints de l'API externe.
3. **`docs/GUIDE_UTILISATEUR.md` :** Documentation claire et structurée destinée aux utilisateurs métier (création d'année, gestion des catégories/pôles, saisie d'une dépense avec TVA et facture PDF, lecture du dashboard, exports).
4. **`docs/DOSSIER_TECHNIQUE.md` :** Documentation complète destinée aux techniciens d'exploitation (architecture conteneurisée, variables d'environnement, déploiement Docker Compose, migrations Alembic, procédure de sauvegarde/restauration PostgreSQL + volume PDF, utilisation de l'API externe avec exemples `curl`).

# Plan d'Exécution
Procède étape par étape de manière méthodique :
1. Initialise l'arborescence du projet, le `docker-compose.yml` et le `.env.example`.
2. Implémente les modèles SQLAlchemy, les migrations Alembic et la logique métier financière (services d'agrégation et calcul TVA) avec leurs tests unitaires.
3. Développe les routes FastAPI (auth, CRUD budgétaire, upload PDF, exports WeasyPrint & XLSX/CSV, API externe par API Key).
4. Développe l'interface frontend TypeScript responsive et ergonomique.
5. Rédige les deux documentations complètes dans `docs/` et vérifie que l'ensemble démarre sans erreur via `docker compose up --build`.
