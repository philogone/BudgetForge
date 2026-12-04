from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import BudgetYear, Category, Expense, Subcategory


def expense_dict(e: Expense, sub: Subcategory, cat: Category, year: int) -> dict:
    return {
        "id": e.id, "year": year, "category_id": cat.id, "category": cat.name,
        "subcategory_id": sub.id, "subcategory": sub.name, "label": e.label,
        "supplier": e.supplier, "expense_date": e.expense_date, "invoice_number": e.invoice_number,
        "comment": e.comment, "status": e.status, "montant_ht": e.montant_ht, "taux_tva": e.taux_tva,
        "montant_tva": e.montant_tva, "montant_ttc": e.montant_ttc,
        "has_pdf": len(e.attachments) > 0, "attachments": e.attachments,
    }


async def fetch_expenses(
    session: AsyncSession, year_row: BudgetYear, category_id: int | None = None,
    subcategory_id: int | None = None, status: str | None = None, q: str | None = None,
) -> list[dict]:
    stmt = (
        select(Expense, Subcategory, Category)
        .join(Subcategory, Subcategory.id == Expense.subcategory_id)
        .join(Category, Category.id == Subcategory.category_id)
        .where(Category.year_id == year_row.id)
        .order_by(Category.position, Category.name, Subcategory.position, Subcategory.name,
                  Expense.expense_date, Expense.id)
    )
    if category_id:
        stmt = stmt.where(Category.id == category_id)
    if subcategory_id:
        stmt = stmt.where(Subcategory.id == subcategory_id)
    if status:
        stmt = stmt.where(Expense.status == status)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(Expense.label.ilike(like) | Expense.supplier.ilike(like) | Expense.invoice_number.ilike(like))
    rows = (await session.execute(stmt)).all()
    return [expense_dict(e, s, c, year_row.year) for e, s, c in rows]
