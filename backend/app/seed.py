"""Jeu de données de démonstration (idempotent) : `python -m app.seed`."""
import asyncio
from datetime import date
from decimal import Decimal

from sqlalchemy import select

from .bootstrap import ensure_first_admin
from .db import SessionLocal
from .models import BudgetYear, Category, Expense, Subcategory
from .services.tva import compute_amounts

TREE = {
    "Infrastructure": {"Cloud AWS": 48000, "Sauvegardes": 12000, "Hébergement": 20000},
    "Licences & SaaS": {"Microsoft 365": 36000, "Outils DevOps": 15000},
    "Télécoms": {"Fibre & liens": 14000, "Mobile": 9000},
    "Prestations": {"Infogérance": 40000, "Conseil & projets": 25000},
    "Matériel": {"Postes de travail": 30000, "Serveurs & réseau": 18000},
}
# (cat, sub, label, supplier, mois, ht, taux, statut, n° facture)
EXPENSES = [
    ("Infrastructure", "Cloud AWS", "Consommation AWS T1", "Amazon Web Services", 3, "11800.00", "20.00", "FACTURE", "AWS-2026-Q1"),
    ("Infrastructure", "Cloud AWS", "Consommation AWS T2", "Amazon Web Services", 6, "12400.00", "20.00", "FACTURE", "AWS-2026-Q2"),
    ("Infrastructure", "Cloud AWS", "Réservation instances 1 an", "Amazon Web Services", 9, "26000.00", "20.00", "ENGAGE", ""),
    ("Infrastructure", "Sauvegardes", "Abonnement Veeam", "Veeam", 2, "9800.00", "20.00", "FACTURE", "VM-4412"),
    ("Infrastructure", "Hébergement", "Baie datacenter", "Equinix", 1, "4500.00", "20.00", "FACTURE", "EQ-0001"),
    ("Licences & SaaS", "Microsoft 365", "Licences M365 E3", "Microsoft", 1, "33000.00", "20.00", "FACTURE", "MS-90021"),
    ("Licences & SaaS", "Outils DevOps", "GitLab Premium", "GitLab", 4, "17500.00", "20.00", "FACTURE", "GL-778"),
    ("Télécoms", "Fibre & liens", "Lien fibre siège", "Orange Business", 5, "3600.00", "20.00", "FACTURE", "OB-5521"),
    ("Télécoms", "Mobile", "Forfaits mobiles", "SFR Business", 7, "2100.00", "20.00", "ENGAGE", ""),
    ("Prestations", "Infogérance", "Infogérance trimestre 1", "Sopra Steria", 3, "10000.00", "20.00", "FACTURE", "SS-1001"),
    ("Prestations", "Conseil & projets", "Audit sécurité", "Wavestone", 8, "18000.00", "20.00", "ENGAGE", ""),
    ("Matériel", "Postes de travail", "Lot 20 laptops", "Dell", 4, "24500.00", "20.00", "FACTURE", "DL-33410"),
    ("Matériel", "Serveurs & réseau", "Commutateurs", "Cisco", 10, "8000.00", "20.00", "PREVISIONNEL", ""),
    ("Infrastructure", "Sauvegardes", "Formation Veeam", "Veeam", 5, "1200.00", "0.00", "FACTURE", "VM-4500"),
    ("Licences & SaaS", "Microsoft 365", "Abonnement Teams Phone", "Microsoft", 6, "1500.00", "5.50", "ENGAGE", ""),
]


async def seed_demo(year: int = 2026) -> None:
    await ensure_first_admin()
    async with SessionLocal() as s:
        if (await s.execute(select(BudgetYear).where(BudgetYear.year == year))).scalar_one_or_none():
            return
        y = BudgetYear(year=year)
        s.add(y)
        await s.flush()
        subs: dict[tuple[str, str], Subcategory] = {}
        for i, (cname, children) in enumerate(TREE.items()):
            c = Category(year_id=y.id, name=cname, position=i)
            s.add(c)
            await s.flush()
            for j, (sname, amount) in enumerate(children.items()):
                sub = Subcategory(category_id=c.id, name=sname, allocated=Decimal(amount), position=j)
                s.add(sub)
                await s.flush()
                subs[(cname, sname)] = sub
        for cat, sub, label, supplier, month, ht, rate, status, inv in EXPENSES:
            h, t, ttc = compute_amounts(Decimal(ht), Decimal(rate))
            s.add(Expense(subcategory_id=subs[(cat, sub)].id, label=label, supplier=supplier,
                          expense_date=date(year, month, 15), invoice_number=inv, status=status,
                          montant_ht=h, taux_tva=Decimal(rate), montant_tva=t, montant_ttc=ttc))
        await s.commit()


if __name__ == "__main__":
    asyncio.run(seed_demo())
    print("Jeu de démonstration chargé.")
