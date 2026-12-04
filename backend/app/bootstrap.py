from sqlalchemy import func, select

from .config import settings
from .db import SessionLocal
from .models import Role, User
from .security import hash_password


async def ensure_first_admin() -> None:
    async with SessionLocal() as s:
        n = (await s.execute(select(func.count()).select_from(User))).scalar_one()
        if n == 0:
            s.add(User(email=settings.first_admin_email.lower(), full_name="Administrateur",
                       password_hash=hash_password(settings.first_admin_password),
                       role=Role.ADMIN_GESTIONNAIRE.value))
            await s.commit()
