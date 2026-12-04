from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..deps import admin_user, current_user
from ..models import BudgetYear, Category, Expense, Subcategory, User
from ..schemas import (BudgetOut, CategoryCreate, CategoryUpdate, IdName, SubcategoryCreate, SubcategoryOut,
                       SubcategoryUpdate, YearCreate, YearOut)
from ..services.aggregation import build_budget, load_year, node_to_dict

router = APIRouter(prefix="/api", tags=["Budget (années, catégories, pôles)"])


async def get_year_or_404(session: AsyncSession, year: int) -> BudgetYear:
    row = await load_year(session, year)
    if not row:
        raise HTTPException(404, f"Année {year} introuvable")
    return row


@router.get("/years", response_model=list[YearOut])
async def list_years(_: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    return (await session.execute(select(BudgetYear).order_by(BudgetYear.year.desc()))).scalars().all()


@router.post("/years", response_model=YearOut, status_code=201,
             summary="Créer une année (option : cloner l'arborescence d'une autre année)")
async def create_year(body: YearCreate, _: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    if await load_year(session, body.year):
        raise HTTPException(409, f"L'année {body.year} existe déjà")
    src = None
    if body.clone_from_year is not None:
        src = await get_year_or_404(session, body.clone_from_year)
    new = BudgetYear(year=body.year)
    session.add(new)
    await session.flush()
    if src:
        cats = (await session.execute(
            select(Category).where(Category.year_id == src.id, Category.active).order_by(Category.position, Category.name)
        )).scalars().all()
        for c in cats:
            nc = Category(year_id=new.id, name=c.name, position=c.position, active=True)
            session.add(nc)
            await session.flush()
            subs = (await session.execute(
                select(Subcategory).where(Subcategory.category_id == c.id, Subcategory.active)
                .order_by(Subcategory.position, Subcategory.name)
            )).scalars().all()
            for s in subs:
                session.add(Subcategory(category_id=nc.id, name=s.name, position=s.position, active=True,
                                        allocated=s.allocated if body.carry_amounts else 0))
    await session.commit()
    return new


@router.delete("/years/{year}", status_code=204, summary="Supprimer une année sans aucune dépense")
async def delete_year(year: int, _: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    row = await get_year_or_404(session, year)
    n = (await session.execute(
        select(func.count(Expense.id)).join(Subcategory, Subcategory.id == Expense.subcategory_id)
        .join(Category, Category.id == Subcategory.category_id).where(Category.year_id == row.id)
    )).scalar_one()
    if n:
        raise HTTPException(409, "Cette année contient des dépenses : suppression impossible")
    await session.delete(row)
    await session.commit()


@router.get("/budgets/{year}", response_model=BudgetOut,
            summary="Arborescence budgétaire complète avec agrégats Bottom-Up")
async def get_budget(year: int, _: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    row = await get_year_or_404(session, year)
    return {"year": year, "total": node_to_dict(await build_budget(session, row))}


@router.post("/years/{year}/categories", response_model=IdName, status_code=201)
async def create_category(year: int, body: CategoryCreate, _: User = Depends(admin_user),
                          session: AsyncSession = Depends(get_session)):
    row = await get_year_or_404(session, year)
    pos = (await session.execute(select(func.coalesce(func.max(Category.position), 0) + 1)
                                 .where(Category.year_id == row.id))).scalar_one()
    c = Category(year_id=row.id, name=body.name.strip(), position=pos)
    session.add(c)
    try:
        await session.commit()
    except IntegrityError:
        raise HTTPException(409, "Une catégorie de ce nom existe déjà pour cette année")
    return c


@router.patch("/categories/{cat_id}", response_model=IdName)
async def update_category(cat_id: int, body: CategoryUpdate, _: User = Depends(admin_user),
                          session: AsyncSession = Depends(get_session)):
    c = await session.get(Category, cat_id)
    if not c:
        raise HTTPException(404, "Catégorie introuvable")
    if body.name is not None:
        c.name = body.name.strip()
    if body.active is not None:
        c.active = body.active
    try:
        await session.commit()
    except IntegrityError:
        raise HTTPException(409, "Une catégorie de ce nom existe déjà pour cette année")
    return c


@router.delete("/categories/{cat_id}", status_code=204)
async def delete_category(cat_id: int, _: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    c = await session.get(Category, cat_id)
    if not c:
        raise HTTPException(404, "Catégorie introuvable")
    n = (await session.execute(
        select(func.count(Expense.id)).join(Subcategory, Subcategory.id == Expense.subcategory_id)
        .where(Subcategory.category_id == c.id)
    )).scalar_one()
    if n:
        raise HTTPException(409, "Des dépenses sont rattachées : désactivez la catégorie plutôt que de la supprimer")
    await session.delete(c)
    await session.commit()


@router.post("/categories/{cat_id}/subcategories", response_model=SubcategoryOut, status_code=201)
async def create_subcategory(cat_id: int, body: SubcategoryCreate, _: User = Depends(admin_user),
                             session: AsyncSession = Depends(get_session)):
    c = await session.get(Category, cat_id)
    if not c:
        raise HTTPException(404, "Catégorie introuvable")
    pos = (await session.execute(select(func.coalesce(func.max(Subcategory.position), 0) + 1)
                                 .where(Subcategory.category_id == cat_id))).scalar_one()
    s = Subcategory(category_id=cat_id, name=body.name.strip(), allocated=body.allocated, position=pos)
    session.add(s)
    try:
        await session.commit()
    except IntegrityError:
        raise HTTPException(409, "Un pôle de ce nom existe déjà dans cette catégorie")
    return s


@router.patch("/subcategories/{sub_id}", response_model=SubcategoryOut)
async def update_subcategory(sub_id: int, body: SubcategoryUpdate, _: User = Depends(admin_user),
                             session: AsyncSession = Depends(get_session)):
    s = await session.get(Subcategory, sub_id)
    if not s:
        raise HTTPException(404, "Sous-catégorie introuvable")
    if body.name is not None:
        s.name = body.name.strip()
    if body.allocated is not None:
        s.allocated = body.allocated
    if body.active is not None:
        s.active = body.active
    try:
        await session.commit()
    except IntegrityError:
        raise HTTPException(409, "Un pôle de ce nom existe déjà dans cette catégorie")
    return s


@router.delete("/subcategories/{sub_id}", status_code=204)
async def delete_subcategory(sub_id: int, _: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    s = await session.get(Subcategory, sub_id)
    if not s:
        raise HTTPException(404, "Sous-catégorie introuvable")
    n = (await session.execute(select(func.count(Expense.id)).where(Expense.subcategory_id == sub_id))).scalar_one()
    if n:
        raise HTTPException(409, "Des dépenses sont rattachées : désactivez le pôle plutôt que de le supprimer")
    await session.delete(s)
    await session.commit()
