"""Agrégation budgétaire Bottom-Up stricte.

Les enveloppes sont saisies UNIQUEMENT sur les sous-catégories. Le total d'une catégorie
est la somme exacte de ses sous-catégories ; le budget global est la somme exacte des
catégories. Aucune valeur n'est stockée aux niveaux 1 et 2 : tout est recalculé.

Définitions :
  - prévisionnel : dépenses PREVISIONNEL (informatif, hors KPIs)
  - engagé       : ENGAGE + FACTURE (commande validée, qu'elle soit facturée ou non)
  - facturé      : FACTURE (consommé)
  - reste à engager = alloué − engagé ; reste à payer = engagé − facturé
  - taux de consommation = facturé / alloué
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import BudgetYear, Category, Expense, Subcategory

ZERO = Decimal("0.00")


@dataclass
class Amounts:
    ht: Decimal = ZERO
    tva: Decimal = ZERO
    ttc: Decimal = ZERO

    def __add__(self, o: "Amounts") -> "Amounts":
        return Amounts(self.ht + o.ht, self.tva + o.tva, self.ttc + o.ttc)

    def __sub__(self, o: "Amounts") -> "Amounts":
        return Amounts(self.ht - o.ht, self.tva - o.tva, self.ttc - o.ttc)


@dataclass
class Node:
    id: int | None
    name: str
    active: bool = True
    level: int = 3  # 1 global, 2 catégorie, 3 sous-catégorie
    allocated: Decimal = ZERO
    forecast: Amounts = field(default_factory=Amounts)
    ordered: Amounts = field(default_factory=Amounts)  # ENGAGE uniquement
    invoiced: Amounts = field(default_factory=Amounts)  # FACTURE
    children: list["Node"] = field(default_factory=list)

    @property
    def engaged(self) -> Amounts:
        return self.ordered + self.invoiced

    def remaining_to_commit(self, basis: str) -> Decimal:
        return self.allocated - getattr(self.engaged, basis)

    @property
    def remaining_to_pay(self) -> Amounts:
        return self.engaged - self.invoiced

    def consumption_rate(self, basis: str) -> Decimal:
        if self.allocated == 0:
            return ZERO
        return (getattr(self.invoiced, basis) / self.allocated * 100).quantize(Decimal("0.01"))

    def roll_up(self) -> "Node":
        """Recalcule ce nœud comme la somme exacte de ses enfants (récursif, ascendant)."""
        if self.children:
            for c in self.children:
                c.roll_up()
            self.allocated = sum((c.allocated for c in self.children), ZERO)
            for attr in ("forecast", "ordered", "invoiced"):
                setattr(self, attr, sum((getattr(c, attr) for c in self.children), Amounts()))
        return self


def build_tree(year: int, categories, subcategories, sums: dict) -> Node:
    """Construction pure (sans I/O).

    `sums` : {(subcategory_id, status): Amounts}. `categories` / `subcategories` exposent
    id, name, active (+ category_id pour les sous-catégories, allocated).
    L'enveloppe d'une sous-catégorie désactivée (ou dont la catégorie est désactivée) est
    comptée pour 0 ; ses dépenses restent comptabilisées (historique).
    """
    root = Node(id=None, name=str(year), level=1)
    cat_nodes: dict[int, Node] = {}
    for c in categories:
        n = Node(id=c.id, name=c.name, active=c.active, level=2)
        cat_nodes[c.id] = n
        root.children.append(n)
    for s in subcategories:
        parent = cat_nodes[s.category_id]
        n = Node(id=s.id, name=s.name, active=s.active, level=3)
        n.allocated = s.allocated if (s.active and parent.active) else ZERO
        n.forecast = sums.get((s.id, "PREVISIONNEL"), Amounts())
        n.ordered = sums.get((s.id, "ENGAGE"), Amounts())
        n.invoiced = sums.get((s.id, "FACTURE"), Amounts())
        parent.children.append(n)
    return root.roll_up()


async def load_year(session: AsyncSession, year: int) -> BudgetYear | None:
    return (await session.execute(select(BudgetYear).where(BudgetYear.year == year))).scalar_one_or_none()


async def build_budget(session: AsyncSession, year_row: BudgetYear) -> Node:
    cats = (
        await session.execute(
            select(Category).where(Category.year_id == year_row.id).order_by(Category.position, Category.name)
        )
    ).scalars().all()
    cat_ids = [c.id for c in cats]
    subs = (
        (
            await session.execute(
                select(Subcategory)
                .where(Subcategory.category_id.in_(cat_ids))
                .order_by(Subcategory.position, Subcategory.name)
            )
        ).scalars().all()
        if cat_ids
        else []
    )
    rows = (
        await session.execute(
            select(
                Expense.subcategory_id,
                Expense.status,
                func.coalesce(func.sum(Expense.montant_ht), 0),
                func.coalesce(func.sum(Expense.montant_tva), 0),
                func.coalesce(func.sum(Expense.montant_ttc), 0),
            )
            .join(Subcategory, Subcategory.id == Expense.subcategory_id)
            .join(Category, Category.id == Subcategory.category_id)
            .where(Category.year_id == year_row.id)
            .group_by(Expense.subcategory_id, Expense.status)
        )
    ).all()
    sums = {(r[0], r[1]): Amounts(Decimal(r[2]), Decimal(r[3]), Decimal(r[4])) for r in rows}
    return build_tree(year_row.year, cats, subs, sums)


def node_to_dict(n: Node, with_children: bool = True) -> dict:
    d = {
        "id": n.id,
        "name": n.name,
        "active": n.active,
        "level": n.level,
        "allocated": n.allocated,
        "forecast": n.forecast,
        "engaged": n.engaged,
        "invoiced": n.invoiced,
        "remaining_to_commit": {"ht": n.remaining_to_commit("ht"), "ttc": n.remaining_to_commit("ttc")},
        "remaining_to_pay": n.remaining_to_pay,
        "consumption_rate": {"ht": n.consumption_rate("ht"), "ttc": n.consumption_rate("ttc")},
    }
    d["children"] = [node_to_dict(c) for c in n.children] if with_children else []
    return d
