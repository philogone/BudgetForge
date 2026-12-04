from fastapi import APIRouter, Depends

from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..deps import api_key_auth
from ..models import ExpenseStatus
from ..schemas import BudgetOut, ExpenseOut
from ..services.aggregation import build_budget, node_to_dict
from ..services.queries import fetch_expenses
from .budget import get_year_or_404

router = APIRouter(prefix="/api/v1/external", tags=["API externe (lecture seule, X-API-Key)"],
                   dependencies=[Depends(api_key_auth)])


@router.get("/budgets/{year}", response_model=BudgetOut,
            summary="Synthèse globale + détail par catégorie et sous-catégorie",
            description="Montants en euros (chaînes décimales). Pour chaque niveau : alloué, prévisionnel, engagé, "
                        "facturé (HT / TVA / TTC), reste à engager (HT/TTC), reste à payer et taux de consommation.")
async def external_budget(year: int, session: AsyncSession = Depends(get_session)):
    row = await get_year_or_404(session, year)
    return {"year": year, "total": node_to_dict(await build_budget(session, row))}


@router.get("/budgets/{year}/expenses", response_model=list[ExpenseOut],
            summary="Liste filtrable des dépenses")
async def external_expenses(year: int, category_id: int | None = None, subcategory_id: int | None = None,
                            status: ExpenseStatus | None = None, session: AsyncSession = Depends(get_session)):
    row = await get_year_or_404(session, year)
    return await fetch_expenses(session, row, category_id, subcategory_id, status.value if status else None)
