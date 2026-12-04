import os
import subprocess
import sys

os.environ["TESTING"] = "1"
os.environ.setdefault("PDF_STORAGE_DIR", "/tmp/budgetforge-test-pdfs")

import httpx  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, User  # noqa: E402
from app.security import hash_password  # noqa: E402


def _alembic(*args):
    subprocess.run([sys.executable, "-m", "alembic", *args], check=True)


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    """Rejoue les migrations Alembic depuis zéro : le schéma testé est celui de la prod."""
    _alembic("downgrade", "base")
    _alembic("upgrade", "head")


@pytest_asyncio.fixture(autouse=True)
async def clean_db(migrated_db):
    async with SessionLocal() as s:
        await s.execute(text("TRUNCATE attachments, expenses, subcategories, categories, budget_years, "
                             "api_keys, users RESTART IDENTITY CASCADE"))
        s.add(User(email="admin@test.io", password_hash=hash_password("adminpass123"),
                   role=Role.ADMIN_GESTIONNAIRE.value))
        s.add(User(email="lecteur@test.io", password_hash=hash_password("lecteurpass123"),
                   role=Role.LECTEUR.value))
        await s.commit()


@pytest_asyncio.fixture
async def client():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def _login(client, email, password):
    r = await client.post("/api/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest_asyncio.fixture
async def admin(client):
    return await _login(client, "admin@test.io", "adminpass123")


@pytest_asyncio.fixture
async def reader(client):
    return await _login(client, "lecteur@test.io", "lecteurpass123")


@pytest_asyncio.fixture
async def budget(client, admin):
    """Année 2026 : Infra (Cloud 1000.00, Backup 500.50) et Licences (SaaS 2000.00)."""
    await client.post("/api/years", json={"year": 2026}, headers=admin)
    infra = (await client.post("/api/years/2026/categories", json={"name": "Infrastructure"}, headers=admin)).json()
    lic = (await client.post("/api/years/2026/categories", json={"name": "Licences"}, headers=admin)).json()
    cloud = (await client.post(f"/api/categories/{infra['id']}/subcategories",
                               json={"name": "Cloud", "allocated": "1000.00"}, headers=admin)).json()
    backup = (await client.post(f"/api/categories/{infra['id']}/subcategories",
                                json={"name": "Backup", "allocated": "500.50"}, headers=admin)).json()
    saas = (await client.post(f"/api/categories/{lic['id']}/subcategories",
                              json={"name": "SaaS", "allocated": "2000.00"}, headers=admin)).json()
    return {"infra": infra, "lic": lic, "cloud": cloud, "backup": backup, "saas": saas}


def expense_payload(sub_id, **kw):
    base = {"subcategory_id": sub_id, "label": "Facture test", "supplier": "ACME", "expense_date": "2026-03-10",
            "invoice_number": "F-1", "status": "FACTURE", "montant_ht": "100.00", "taux_tva": "20.00"}
    base.update(kw)
    return base


PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
