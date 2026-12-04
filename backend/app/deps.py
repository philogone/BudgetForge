from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_session
from .models import ApiKey, Role, User
from .security import decode_token, hash_api_key

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def current_user(token: str = Depends(oauth2), session: AsyncSession = Depends(get_session)) -> User:
    uid = decode_token(token)
    user = await session.get(User, uid) if uid else None
    if not user or not user.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentification invalide",
                            headers={"WWW-Authenticate": "Bearer"})
    return user


async def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != Role.ADMIN_GESTIONNAIRE.value:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Droits administrateur requis")
    return user


async def api_key_auth(key: str | None = Security(api_key_header), session: AsyncSession = Depends(get_session)) -> ApiKey:
    if not key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "En-tête X-API-Key manquant")
    row = (await session.execute(select(ApiKey).where(ApiKey.key_hash == hash_api_key(key)))).scalar_one_or_none()
    if not row or not row.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Clé API invalide ou révoquée")
    row.last_used_at = datetime.now(timezone.utc)
    await session.commit()
    return row
