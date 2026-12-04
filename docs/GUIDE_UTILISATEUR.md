# BudgetForge — Guide utilisateur

Ce guide s'adresse aux gestionnaires et lecteurs qui pilotent le budget IT. Aucune compétence technique n'est requise.

## 1. Se connecter

1. Ouvrez l'adresse fournie par votre équipe technique (par défaut `http://<serveur>:8080`).
2. Saisissez votre e-mail et votre mot de passe.

Deux rôles existent :

| Rôle | Ce que vous pouvez faire |
|---|---|
| **Gestionnaire** (`ADMIN_GESTIONNAIRE`) | Tout : années, catégories, pôles, enveloppes, dépenses, justificatifs PDF, utilisateurs, clés API, exports. |
| **Lecteur** (`LECTEUR`) | Consulter le dashboard, les dépenses et les PDF, et générer des exports. Aucune modification. |

Le sélecteur **Année** (en haut à droite) s'applique à toutes les pages.

## 2. Comprendre la structure du budget

Le budget est organisé **par année civile** sur trois niveaux :

```
Budget annuel global            ← calculé
└── Catégorie principale        ← calculée (ex. Infrastructure)
    └── Sous-catégorie / pôle   ← seul niveau où l'on saisit une enveloppe (ex. Cloud AWS)
```

**Règle d'or : on ne saisit une enveloppe que sur les pôles.** Le total d'une catégorie est toujours la somme exacte de ses pôles, et le budget global la somme exacte des catégories. Il est impossible de les modifier à la main : ils se mettent à jour tout seuls.

## 3. Créer une année (onglet *Budget*)

1. Cliquez sur **+ Nouvelle année**.
2. Saisissez l'année (ex. 2027).
3. Deux options :
   - **Partir de zéro** : année vide.
   - **Cloner l'arborescence depuis N-1** : reprend les catégories et pôles *actifs*. Cochez **Reconduire aussi les montants** pour copier les enveloppes ; sinon elles démarrent à 0 €.
4. Validez : l'année devient la vue courante.

Les années sont indépendantes : renommer, ajouter ou désactiver une catégorie en 2027 ne modifie jamais 2026.

## 4. Gérer catégories et pôles (onglet *Budget*)

| Action | Comment |
|---|---|
| Ajouter une catégorie | **+ Catégorie** |
| Ajouter un pôle | **+ Pôle** sur la ligne de la catégorie |
| Fixer une enveloppe | Saisissez le montant dans la case du pôle puis `Entrée` ou cliquez ailleurs |
| Renommer | **Renommer** (catégorie ou pôle) |
| Désactiver / réactiver | **Désactiver** : le pôle n'accepte plus de nouvelles dépenses et son enveloppe n'est plus comptée dans les totaux. Les dépenses déjà saisies restent visibles et comptabilisées. |
| Supprimer | **Supprimer** : possible uniquement s'il n'y a aucune dépense rattachée (sinon, désactivez). |

> Les enveloppes sont exprimées en euros. Sur le dashboard, elles sont comparées au montant **HT** ou **TTC** selon la bascule choisie (voir §7).

## 5. Saisir une dépense (onglet *Dépenses*)

1. **+ Nouvelle dépense**.
2. Renseignez :
   - **Catégorie › pôle** (obligatoire) ;
   - **Libellé**, **fournisseur**, **N° de facture**, **commentaire** ;
   - **Date** : doit appartenir à l'année sélectionnée ;
   - **Statut** :
     - *Prévisionnel* : budgété, pas encore décidé ;
     - *Engagé* : commande validée ;
     - *Facturé* : facture reçue / payée.
3. **Montants et TVA** :
   - saisissez le **Montant HT** ;
   - choisissez le **taux de TVA** (20 %, 10 %, 5,5 %, 0 %) ou saisissez un taux libre ;
   - la **TVA est calculée automatiquement** (arrondie au centime) et le **TTC = HT + TVA** s'affiche ;
   - si la facture présente un écart d'arrondi, vous pouvez **corriger le montant de TVA** (écart maximal accepté : 1 €).
4. Cliquez sur **Créer la dépense**. La fenêtre reste ouverte pour joindre les justificatifs.

Vous pouvez filtrer la liste par catégorie, pôle, statut ou texte (libellé, fournisseur, n° de facture). Le total HT / TVA / TTC de la sélection est affiché en bas du tableau.

### Joindre une facture PDF

- Dans la fenêtre de la dépense, section **Justificatifs PDF**, choisissez un ou plusieurs fichiers `.pdf`.
- Seuls de vrais PDF sont acceptés, dans la limite de taille configurée (10 Mo par défaut). Un fichier invalide fait refuser l'ensemble de l'envoi.
- **Doublons** : le même fichier ne peut pas être rattaché deux fois à la même dépense ; s'il existe déjà sur une autre dépense, un avertissement vous l'indique (le fichier est tout de même enregistré).
- **Aperçu** ouvre le PDF dans un nouvel onglet ; **Télécharger** l'enregistre.
- Une dépense *Facturée* sans PDF est signalée **⚠ manquant** dans la liste et dans les alertes du dashboard.

## 6. Modifier ou supprimer

- **Modifier** rouvre la fenêtre ; changer le HT ou le taux recalcule la TVA.
- **✕** supprime la dépense **et** ses justificatifs (action irréversible, une confirmation est demandée).

## 7. Lire le dashboard

- **HT / TTC** (en haut à droite) : bascule tout le dashboard. Le récapitulatif **TVA** reste affiché dans les deux modes.
- **Indicateurs clés** :

| Indicateur | Définition |
|---|---|
| Budget alloué | Somme des enveloppes des pôles actifs |
| Budget engagé | Dépenses *Engagées* + *Facturées* (le prévisionnel n'est pas compté) |
| Budget facturé (consommé) | Dépenses *Facturées* |
| Reste à engager | Alloué − Engagé (rouge si négatif) |
| Reste à payer | Engagé − Facturé |
| Taux de consommation | Facturé ÷ Alloué |

- **Graphiques** : répartition de l'enveloppe par catégorie ; alloué / engagé / facturé par catégorie ; évolution **mensuelle** engagé vs facturé (selon la date de la dépense).
- **Tableau** : cliquez sur ▸ pour déplier une catégorie et voir ses pôles avec leur **jauge de consommation** (verte, orange au-delà de 85 %, rouge en dépassement).
- **Alertes** :
  - *Dépassement* : un pôle dont l'engagé dépasse l'enveloppe ;
  - *Facturé sans justificatif PDF* : dépenses à régulariser.

## 8. Exporter (onglet *Exports*)

Choisissez le périmètre : tout le budget, une **catégorie**, ou un **pôle**.

| Export | Contenu |
|---|---|
| **PDF** | Page de garde et KPIs HT/TVA/TTC, synthèse par catégories, détail par pôles. Pour une catégorie ou un pôle : liste détaillée des dépenses et présence des justificatifs. Pieds de page « Page X / Y ». |
| **XLSX** | Classeur multi-onglets : *Synthèse*, *Dépenses* (filtrables, totaux), puis un onglet par catégorie. |
| **CSV** | Séparateur `;`, encodage UTF-8, décimales à virgule : s'ouvre directement dans Excel. |

Colonnes tableur : Année, Catégorie, Sous-catégorie, Fournisseur, Libellé, Statut, Date, N° Facture, Montant HT, Taux TVA, Montant TVA, Montant TTC, Justificatif PDF (Oui/Non).

## 9. Administration (gestionnaires)

- **Utilisateurs** : créer un compte, changer le rôle, désactiver, réinitialiser un mot de passe (8 caractères minimum). Le dernier gestionnaire actif ne peut pas être rétrogradé ni désactivé.
- **Clés API** : pour qu'une application tierce lise le budget. Saisissez un nom puis **Générer une clé**. **La clé n'est affichée qu'une seule fois** : copiez-la immédiatement. **Révoquer** coupe l'accès instantanément.

## 10. Questions fréquentes

- *« Ma dépense est refusée : date hors de l'année »* → la date doit appartenir à l'année budgétaire sélectionnée.
- *« Impossible de supprimer un pôle »* → des dépenses y sont rattachées ; désactivez-le.
- *« Le total d'une catégorie ne correspond pas à ce que j'ai saisi »* → seules les enveloppes des pôles **actifs** comptent.
- *« TVA refusée »* → l'écart avec la TVA calculée dépasse 1 € ; vérifiez le taux plutôt que de forcer le montant.
