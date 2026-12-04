from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..deps import admin_user, current_user
from ..models import ApiKey, Role, User
from ..schemas import (ApiKeyCreate, ApiKeyCreated, ApiKeyOut, Token, UserCreate, UserOut, UserUpdate)
from ..security import create_access_token, generate_api_key, hash_password, verify_password
from datetime import datetime, timezone

router = APIRouter(prefix="/api", tags=["Authentification & administration"])


@router.post("/auth/login", response_model=Token, summary="Obtenir un jeton JWT (username = e-mail)")
async def login(form: OAuth2PasswordRequestForm = Depends(), session: AsyncSession = Depends(get_session)):
    user = (await session.execute(select(User).where(func.lower(User.email) == form.username.lower()))).scalar_one_or_none()
    if not user or not user.active or not verify_password(form.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Identifiants incorrects")
    return Token(access_token=create_access_token(user.id))


@router.get("/auth/me", response_model=UserOut)
async def me(user: User = Depends(current_user)):
    return user


@router.get("/users", response_model=list[UserOut])
async def list_users(_: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    return (await session.execute(select(User).order_by(User.email))).scalars().all()


@router.post("/users", response_model=UserOut, status_code=201)
async def create_user(body: UserCreate, _: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    exists = (await session.execute(select(User).where(func.lower(User.email) == body.email.lower()))).scalar_one_or_none()
    if exists:
        raise HTTPException(409, "Un utilisateur avec cet e-mail existe déjà")
    u = User(email=body.email.lower(), full_name=body.full_name, role=body.role.value,
             password_hash=hash_password(body.password))
    session.add(u)
    await session.commit()
    return u


async def _admins_count(session: AsyncSession) -> int:
    return (await session.execute(
        select(func.count()).select_from(User).where(User.role == Role.ADMIN_GESTIONNAIRE.value, User.active)
    )).scalar_one()


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(user_id: int, body: UserUpdate, admin: User = Depends(admin_user),
                      session: AsyncSession = Depends(get_session)):
    u = await session.get(User, user_id)
    if not u:
        raise HTTPException(404, "Utilisateur introuvable")
    losing_admin = u.role == Role.ADMIN_GESTIONNAIRE.value and u.active and (
        (body.role is not None and body.role != Role.ADMIN_GESTIONNAIRE) or body.active is False)
    if losing_admin and await _admins_count(session) <= 1:
        raise HTTPException(409, "Impossible de retirer le dernier administrateur actif")
    if body.full_name is not None:
        u.full_name = body.full_name
    if body.password:
        u.password_hash = hash_password(body.password)
    if body.role is not None:
        u.role = body.role.value
    if body.active is not None:
        u.active = body.active
    await session.commit()
    return u


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(user_id: int, admin: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    u = await session.get(User, user_id)
    if not u:
        raise HTTPException(404, "Utilisateur introuvable")
    if u.id == admin.id:
        raise HTTPException(409, "Vous ne pouvez pas supprimer votre propre compte")
    await session.delete(u)
    await session.commit()


@router.get("/api-keys", response_model=list[ApiKeyOut])
async def list_keys(_: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    return (await session.execute(select(ApiKey).order_by(ApiKey.id.desc()))).scalars().all()


@router.post("/api-keys", response_model=ApiKeyCreated, status_code=201,
             summary="Générer une clé API (affichée une seule fois)")
async def create_key(body: ApiKeyCreate, _: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    key, prefix, key_hash = generate_api_key()
    row = ApiKey(name=body.name, prefix=prefix, key_hash=key_hash)
    session.add(row)
    await session.commit()
    return {**ApiKeyOut.model_validate(row).model_dump(), "key": key}


@router.delete("/api-keys/{key_id}", response_model=ApiKeyOut, summary="Révoquer une clé API")
async def revoke_key(key_id: int, _: User = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    row = await session.get(ApiKey, key_id)
    if not row:
        raise HTTPException(404, "Clé introuvable")
    row.active = False
    row.revoked_at = datetime.now(timezone.utc)
    await session.commit()
    return row
