from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..db import get_session
from ..deps import admin_user, current_user
from ..models import Attachment, BudgetYear, Category, Expense, ExpenseStatus, Subcategory, User
from ..schemas import AttachmentOut, ExpenseCreate, ExpenseOut, ExpenseUpdate
from ..services import storage
from ..services.queries import expense_dict, fetch_expenses
from ..services.tva import compute_amounts
from .budget import get_year_or_404

router = APIRouter(prefix="/api", tags=["Dépenses & justificatifs"])


async def _context(session: AsyncSession, sub_id: int) -> tuple[Subcategory, Category, BudgetYear]:
    sub = await session.get(Subcategory, sub_id)
    if not sub:
        raise HTTPException(404, "Sous-catégorie introuvable")
    cat = await session.get(Category, sub.category_id)
    year = await session.get(BudgetYear, cat.year_id)
    return sub, cat, year


def _amounts(ht, rate, override):
    try:
        return compute_amounts(ht, rate, override, settings.vat_rounding_tolerance)
    except ValueError as e:
        raise HTTPException(422, str(e))


async def _out(session: AsyncSession, e: Expense) -> dict:
    sub, cat, year = await _context(session, e.subcategory_id)
    return expense_dict(e, sub, cat, year.year)


@router.get("/years/{year}/expenses", response_model=list[ExpenseOut])
async def list_expenses(year: int, category_id: int | None = None, subcategory_id: int | None = None,
                        status: ExpenseStatus | None = None, q: str | None = None,
                        _: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    row = await get_year_or_404(session, year)
    return await fetch_expenses(session, row, category_id, subcategory_id, status.value if status else None, q)


@router.post("/expenses", response_model=ExpenseOut, status_code=201,
             summary="Créer une dépense (TVA calculée automatiquement si non fournie)")
async def create_expense(body: ExpenseCreate, _: User = Depends(admin_user),
                         session: AsyncSession = Depends(get_session)):
    sub, cat, year = await _context(session, body.subcategory_id)
    if not (sub.active and cat.active):
        raise HTTPException(409, "Ce pôle (ou sa catégorie) est désactivé")
    if body.expense_date.year != year.year:
        raise HTTPException(422, f"La date doit appartenir à l'année budgétaire {year.year}")
    ht, tva, ttc = _amounts(body.montant_ht, body.taux_tva, body.montant_tva)
    e = Expense(subcategory_id=sub.id, label=body.label, supplier=body.supplier, expense_date=body.expense_date,
                invoice_number=body.invoice_number, comment=body.comment, status=body.status.value,
                montant_ht=ht, taux_tva=body.taux_tva, montant_tva=tva, montant_ttc=ttc)
    session.add(e)
    await session.commit()
    await session.refresh(e)
    return expense_dict(e, sub, cat, year.year)


@router.get("/expenses/{expense_id}", response_model=ExpenseOut)
async def get_expense(expense_id: int, _: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    e = await session.get(Expense, expense_id)
    if not e:
        raise HTTPException(404, "Dépense introuvable")
    return await _out(session, e)


@router.patch("/expenses/{expense_id}", response_model=ExpenseOut)
async def update_expense(expense_id: int, body: ExpenseUpdate, _: User = Depends(admin_user),
                         session: AsyncSession = Depends(get_session)):
    e = await session.get(Expense, expense_id)
    if not e:
        raise HTTPException(404, "Dépense introuvable")
    data = body.model_dump(exclude_unset=True)
    sub, cat, year = await _context(session, data.get("subcategory_id", e.subcategory_id))
    if "subcategory_id" in data and data["subcategory_id"] != e.subcategory_id:
        old_year = (await _context(session, e.subcategory_id))[2]
        if old_year.id != year.id:
            raise HTTPException(409, "Une dépense ne peut pas changer d'année budgétaire")
        if not (sub.active and cat.active):
            raise HTTPException(409, "Ce pôle (ou sa catégorie) est désactivé")
        e.subcategory_id = sub.id
    if "expense_date" in data:
        if data["expense_date"].year != year.year:
            raise HTTPException(422, f"La date doit appartenir à l'année budgétaire {year.year}")
        e.expense_date = data["expense_date"]
    for f in ("label", "supplier", "invoice_number", "comment"):
        if f in data and data[f] is not None:
            setattr(e, f, data[f])
    if "status" in data and data["status"] is not None:
        e.status = data["status"].value
    ht = data.get("montant_ht", e.montant_ht)
    rate = data.get("taux_tva", e.taux_tva)
    if {"montant_ht", "taux_tva", "montant_tva"} & data.keys():
        e.montant_ht, e.montant_tva, e.montant_ttc = _amounts(ht, rate, data.get("montant_tva"))
        e.taux_tva = rate
    await session.commit()
    await session.refresh(e)
    return expense_dict(e, sub, cat, year.year)


@router.delete("/expenses/{expense_id}", status_code=204)
async def delete_expense(expense_id: int, _: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    e = await session.get(Expense, expense_id)
    if not e:
        raise HTTPException(404, "Dépense introuvable")
    names = [a.stored_name for a in e.attachments]
    await session.delete(e)
    await session.commit()
    for n in names:
        storage.delete_pdf(n)


@router.post("/expenses/{expense_id}/attachments", response_model=list[AttachmentOut], status_code=201,
             summary="Téléverser un ou plusieurs justificatifs PDF")
async def upload_attachments(expense_id: int, files: list[UploadFile] = File(...), _: User = Depends(admin_user),
                             session: AsyncSession = Depends(get_session)):
    e = await session.get(Expense, expense_id)
    if not e:
        raise HTTPException(404, "Dépense introuvable")
    # Validation de tous les fichiers avant toute écriture
    validated = [(f, *await storage.read_validated_pdf(f)) for f in files]
    existing = {a.sha256 for a in e.attachments}
    created, seen = [], set()
    for f, data, digest in validated:
        if digest in existing or digest in seen:
            raise HTTPException(409, f"« {f.filename} » : ce fichier est déjà rattaché à cette dépense (doublon)")
        seen.add(digest)
    for f, data, digest in validated:
        other = (await session.execute(
            select(Attachment.expense_id).where(Attachment.sha256 == digest).limit(1))).scalar_one_or_none()
        stored = storage.save_pdf(data)
        att = Attachment(expense_id=e.id, original_name=(f.filename or "justificatif.pdf")[:255],
                         stored_name=stored, sha256=digest, size=len(data))
        session.add(att)
        await session.flush()
        out = AttachmentOut.model_validate(att)
        out.duplicate_of_expense_id = other
        created.append(out)
    await session.commit()
    return created


async def _attachment(session: AsyncSession, att_id: int) -> Attachment:
    a = await session.get(Attachment, att_id)
    if not a:
        raise HTTPException(404, "Justificatif introuvable")
    return a


@router.get("/attachments/{att_id}/download", summary="Télécharger (ou prévisualiser avec inline=true) un justificatif")
async def download_attachment(att_id: int, inline: bool = False, _: User = Depends(current_user),
                              session: AsyncSession = Depends(get_session)):
    a = await _attachment(session, att_id)
    path = storage.pdf_path(a.stored_name)
    if not path.exists():
        raise HTTPException(410, "Fichier absent du stockage")
    return FileResponse(path, media_type="application/pdf", filename=a.original_name,
                        content_disposition_type="inline" if inline else "attachment")


@router.delete("/attachments/{att_id}", status_code=204)
async def delete_attachment(att_id: int, _: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    a = await _attachment(session, att_id)
    name = a.stored_name
    await session.delete(a)
    await session.commit()
    storage.delete_pdf(name)
