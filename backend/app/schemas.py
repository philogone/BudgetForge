from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from .models import ExpenseStatus, Role

Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2, ge=0)]
Rate = Annotated[Decimal, Field(max_digits=5, decimal_places=2, ge=0, le=100)]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- Auth / utilisateurs / clés API
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    role: Role
    active: bool


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = ""
    password: str = Field(min_length=8)
    role: Role = Role.LECTEUR


class UserUpdate(BaseModel):
    full_name: str | None = None
    password: str | None = Field(default=None, min_length=8)
    role: Role | None = None
    active: bool | None = None


class ApiKeyOut(ORM):
    id: int
    name: str
    prefix: str
    active: bool
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class ApiKeyCreated(ApiKeyOut):
    key: str  # affichée une seule fois


# ---- Budget
class AmountsOut(BaseModel):
    ht: Decimal
    tva: Decimal
    ttc: Decimal


class ByBasis(BaseModel):
    ht: Decimal
    ttc: Decimal


class NodeOut(BaseModel):
    id: int | None
    name: str
    active: bool
    level: int
    allocated: Decimal
    forecast: AmountsOut
    engaged: AmountsOut
    invoiced: AmountsOut
    remaining_to_commit: ByBasis
    remaining_to_pay: AmountsOut
    consumption_rate: ByBasis
    children: list["NodeOut"] = []


class BudgetOut(BaseModel):
    year: int
    total: NodeOut


class YearOut(ORM):
    id: int
    year: int


class YearCreate(BaseModel):
    year: int = Field(ge=2000, le=2100)
    clone_from_year: int | None = None
    carry_amounts: bool = False


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    active: bool | None = None


class SubcategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    allocated: Money = Decimal("0.00")


class SubcategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    allocated: Money | None = None
    active: bool | None = None


class IdName(ORM):
    id: int
    name: str
    active: bool


class SubcategoryOut(IdName):
    category_id: int
    allocated: Decimal


# ---- Dépenses
class AttachmentOut(ORM):
    id: int
    original_name: str
    sha256: str
    size: int
    created_at: datetime
    duplicate_of_expense_id: int | None = None


class ExpenseBase(BaseModel):
    label: str = Field(min_length=1, max_length=255)
    supplier: str = ""
    expense_date: date
    invoice_number: str = ""
    comment: str = ""
    status: ExpenseStatus = ExpenseStatus.PREVISIONNEL
    montant_ht: Money
    taux_tva: Rate = Decimal("20.00")


class ExpenseCreate(ExpenseBase):
    subcategory_id: int
    montant_tva: Money | None = None  # si absent : calculé


class ExpenseUpdate(BaseModel):
    subcategory_id: int | None = None
    label: str | None = Field(default=None, min_length=1, max_length=255)
    supplier: str | None = None
    expense_date: date | None = None
    invoice_number: str | None = None
    comment: str | None = None
    status: ExpenseStatus | None = None
    montant_ht: Money | None = None
    taux_tva: Rate | None = None
    montant_tva: Money | None = None


class ExpenseOut(BaseModel):
    id: int
    year: int
    category_id: int
    category: str
    subcategory_id: int
    subcategory: str
    label: str
    supplier: str
    expense_date: date
    invoice_number: str
    comment: str
    status: ExpenseStatus
    montant_ht: Decimal
    taux_tva: Decimal
    montant_tva: Decimal
    montant_ttc: Decimal
    has_pdf: bool
    attachments: list[AttachmentOut] = []


# ---- Dashboard
class MonthPoint(BaseModel):
    month: int
    engaged: Decimal
    invoiced: Decimal


class OverrunAlert(BaseModel):
    category: str
    subcategory: str
    allocated: Decimal
    engaged: Decimal
    overrun: Decimal


class MissingProofAlert(BaseModel):
    expense_id: int
    label: str
    supplier: str
    invoice_number: str
    amount: Decimal


class Kpis(BaseModel):
    allocated: Decimal
    engaged: Decimal
    invoiced: Decimal
    remaining_to_commit: Decimal
    remaining_to_pay: Decimal
    consumption_rate: Decimal
    total_vat_engaged: Decimal
    total_vat_invoiced: Decimal


class DashboardOut(BaseModel):
    year: int
    basis: str
    kpis: Kpis
    categories: list[NodeOut]
    monthly: list[MonthPoint]
    overruns: list[OverrunAlert]
    missing_proofs: list[MissingProofAlert]
