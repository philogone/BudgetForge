from decimal import Decimal
from enum import Enum

from fastapi import APIRouter, Depends
from sqlalchemy import extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..deps import current_user
from ..models import Category, Expense, Subcategory, User
from ..schemas import DashboardOut
from ..services.aggregation import ZERO, build_budget, node_to_dict
from ..services.queries import fetch_expenses
from .budget import get_year_or_404

router = APIRouter(prefix="/api", tags=["Dashboard"])


class Basis(str, Enum):
    ht = "ht"
    ttc = "ttc"


async def compute_dashboard(session: AsyncSession, year_row, basis: str) -> dict:
    root = await build_budget(session, year_row)
    b = basis
    kpis = {
        "allocated": root.allocated,
        "engaged": getattr(root.engaged, b),
        "invoiced": getattr(root.invoiced, b),
        "remaining_to_commit": root.remaining_to_commit(b),
        "remaining_to_pay": getattr(root.remaining_to_pay, b),
        "consumption_rate": root.consumption_rate(b),
        "total_vat_engaged": root.engaged.tva,
        "total_vat_invoiced": root.invoiced.tva,
    }
    col = Expense.montant_ht if b == "ht" else Expense.montant_ttc
    rows = (await session.execute(
        select(extract("month", Expense.expense_date).label("m"), Expense.status, func.sum(col))
        .join(Subcategory, Subcategory.id == Expense.subcategory_id)
        .join(Category, Category.id == Subcategory.category_id)
        .where(Category.year_id == year_row.id, Expense.status.in_(["ENGAGE", "FACTURE"]))
        .group_by("m", Expense.status)
    )).all()
    eng = {m: ZERO for m in range(1, 13)}
    inv = {m: ZERO for m in range(1, 13)}
    for m, status, total in rows:
        m = int(m)
        eng[m] += Decimal(total)  # engagé = ENGAGE + FACTURE
        if status == "FACTURE":
            inv[m] += Decimal(total)
    monthly = [{"month": m, "engaged": eng[m], "invoiced": inv[m]} for m in range(1, 13)]
    overruns = []
    for cat in root.children:
        for sub in cat.children:
            spent = getattr(sub.engaged, b)
            if spent > sub.allocated:
                overruns.append({"category": cat.name, "subcategory": sub.name, "allocated": sub.allocated,
                                 "engaged": spent, "overrun": spent - sub.allocated})
    missing = [
        {"expense_id": e["id"], "label": e["label"], "supplier": e["supplier"],
         "invoice_number": e["invoice_number"], "amount": e["montant_ht"] if b == "ht" else e["montant_ttc"]}
        for e in await fetch_expenses(session, year_row, status="FACTURE") if not e["has_pdf"]
    ]
    return {"year": year_row.year, "basis": b, "kpis": kpis,
            "categories": [node_to_dict(c) for c in root.children],
            "monthly": monthly, "overruns": overruns, "missing_proofs": missing}


@router.get("/dashboard/{year}", response_model=DashboardOut, summary="Dashboard de pilotage (basis=ht|ttc)")
async def dashboard(year: int, basis: Basis = Basis.ht, _: User = Depends(current_user),
                    session: AsyncSession = Depends(get_session)):
    return await compute_dashboard(session, await get_year_or_404(session, year), basis.value)
