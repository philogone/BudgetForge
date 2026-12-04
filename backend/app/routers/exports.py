import asyncio
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..deps import current_user
from ..models import ExpenseStatus, User
from ..services.aggregation import Node, build_budget, node_to_dict
from ..services.exports import build_csv, build_xlsx, render_pdf
from ..services.queries import fetch_expenses
from .budget import get_year_or_404

router = APIRouter(prefix="/api/exports", tags=["Exports (PDF, XLSX, CSV)"])


def _pdf(content: bytes, name: str) -> Response:
    return Response(content, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


async def _report(session, year: int, category_id: int | None, subcategory_id: int | None) -> tuple[str, dict]:
    row = await get_year_or_404(session, year)
    root = await build_budget(session, row)
    cats = root.children
    if subcategory_id is not None:
        cats = [Node(**{**c.__dict__, "children": [s for s in c.children if s.id == subcategory_id]})
                for c in root.children if any(s.id == subcategory_id for s in c.children)]
        scope = "subcategory"
    elif category_id is not None:
        cats = [c for c in root.children if c.id == category_id]
        scope = "category"
    else:
        scope = "global"
    if scope != "global" and not cats:
        raise HTTPException(404, "Catégorie ou sous-catégorie introuvable pour cette année")
    expenses = await fetch_expenses(session, row, category_id, subcategory_id)
    by_sub: dict[int, list[dict]] = {}
    for e in expenses:
        by_sub.setdefault(e["subcategory_id"], []).append(e)
    return scope, {"year": year, "root": node_to_dict(root), "cats": [node_to_dict(c) for c in cats],
                   "expenses_by_sub": by_sub}


@router.get("/{year}/budget.pdf", summary="PDF du budget global annuel")
async def pdf_budget(year: int, _: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    scope, ctx = await _report(session, year, None, None)
    content = await asyncio.to_thread(render_pdf, "report.html", scope=scope, **ctx)
    return _pdf(content, f"budget_{year}.pdf")


@router.get("/{year}/categories/{category_id}.pdf", summary="PDF d'une catégorie principale")
async def pdf_category(year: int, category_id: int, _: User = Depends(current_user),
                       session: AsyncSession = Depends(get_session)):
    scope, ctx = await _report(session, year, category_id, None)
    content = await asyncio.to_thread(render_pdf, "report.html", scope=scope, **ctx)
    return _pdf(content, f"budget_{year}_categorie_{category_id}.pdf")


@router.get("/{year}/subcategories/{subcategory_id}.pdf", summary="PDF d'une sous-catégorie / pôle")
async def pdf_subcategory(year: int, subcategory_id: int, _: User = Depends(current_user),
                          session: AsyncSession = Depends(get_session)):
    scope, ctx = await _report(session, year, None, subcategory_id)
    content = await asyncio.to_thread(render_pdf, "report.html", scope=scope, **ctx)
    return _pdf(content, f"budget_{year}_pole_{subcategory_id}.pdf")


async def _tabular(session, year, category_id, subcategory_id, status):
    row = await get_year_or_404(session, year)
    return row, await fetch_expenses(session, row, category_id, subcategory_id, status.value if status else None)


@router.get("/{year}/expenses.csv", summary="Export CSV (UTF-8, séparateur ;)")
async def export_csv(year: int, category_id: int | None = None, subcategory_id: int | None = None,
                     status: ExpenseStatus | None = None, _: User = Depends(current_user),
                     session: AsyncSession = Depends(get_session)):
    _, expenses = await _tabular(session, year, category_id, subcategory_id, status)
    return Response(build_csv(expenses), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="depenses_{year}.csv"'})


@router.get("/{year}/expenses.xlsx", summary="Export XLSX multi-onglets")
async def export_xlsx(year: int, category_id: int | None = None, subcategory_id: int | None = None,
                      status: ExpenseStatus | None = None, _: User = Depends(current_user),
                      session: AsyncSession = Depends(get_session)):
    row, expenses = await _tabular(session, year, category_id, subcategory_id, status)
    tree = node_to_dict(await build_budget(session, row))
    content = await asyncio.to_thread(build_xlsx, year, tree, expenses)
    return Response(content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="depenses_{year}.xlsx"'})
