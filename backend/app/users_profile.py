from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from sqlalchemy import func, or_, select

from app.dependencies import CurrentUser, DbDep, require_roles
from app.models import AuditLog, OrganizationSettings, Role, RoleName, User
from app.security import hash_password, verify_password

admin_only = [Depends(require_roles(RoleName.ADMIN))]
users = APIRouter(prefix="/users", tags=["users"], dependencies=admin_only)
profile = APIRouter(prefix="/profile", tags=["profile"])
organization = APIRouter(prefix="/settings", tags=["settings"])


def api_error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message, "details": {}})


def normalize_email(value: str) -> str:
    return value.strip().lower()


def audit(
    db: DbDep, actor: User, action: str, resource_type: str, resource_id: int | None, changes: str | None = None
) -> None:
    db.add(
        AuditLog(
            user_id=actor.id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            occurred_at=datetime.now(UTC),
            changes=changes,
        )
    )


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: RoleName
    is_active: bool
    must_change_password: bool
    last_login_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @field_validator("role", mode="before")
    @classmethod
    def role_value(cls, value):
        return value.name if hasattr(value, "name") else value


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=150)
    role: RoleName
    password: str = Field(min_length=12, max_length=128)
    must_change_password: bool = True

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return normalize_email(value)


class UserUpdate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=150)
    role: RoleName

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return normalize_email(value)


class UserPage(BaseModel):
    items: list[UserView]
    total: int
    page: int
    page_size: int


def user_or_404(db: DbDep, item_id: int) -> User:
    item = db.get(User, item_id)
    if item is None or item.archived_at is not None:
        raise api_error(404, "USER_NOT_FOUND", "Utilisateur introuvable.")
    return item


def role(db: DbDep, name: RoleName) -> Role:
    item = db.scalar(select(Role).where(Role.name == name))
    if item is None:
        raise api_error(409, "ROLE_NOT_FOUND", "Rôle indisponible.")
    return item


def ensure_admin_survives(db: DbDep, target: User) -> None:
    if target.role.name != RoleName.ADMIN or not target.is_active:
        return
    count = (
        db.scalar(
            select(func.count(User.id))
            .join(Role)
            .where(Role.name == RoleName.ADMIN, User.is_active.is_(True), User.archived_at.is_(None))
        )
        or 0
    )
    if count <= 1:
        raise api_error(409, "LAST_ADMIN", "Le dernier administrateur actif doit être conservé.")


@users.get("", response_model=UserPage)
def list_users(
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=100)] = None,
    role_name: RoleName | None = None,
    is_active: bool | None = None,
    sort_by: Literal["email", "full_name", "created_at", "last_login_at"] = "email",
    sort_dir: Literal["asc", "desc"] = "asc",
) -> dict:
    query = select(User).where(User.archived_at.is_(None))
    count = select(func.count(User.id)).where(User.archived_at.is_(None))
    conditions = []
    if search:
        term = f"%{search}%"
        conditions.append(or_(User.email.ilike(term), User.full_name.ilike(term)))
    if role_name:
        query, count = query.join(Role), count.join(Role)
        conditions.append(Role.name == role_name)
    if is_active is not None:
        conditions.append(User.is_active == is_active)
    for condition in conditions:
        query, count = query.where(condition), count.where(condition)
    column = {
        "email": User.email,
        "full_name": User.full_name,
        "created_at": User.created_at,
        "last_login_at": User.last_login_at,
    }[sort_by]
    order = column.desc() if sort_dir == "desc" else column.asc()
    return {
        "items": list(db.scalars(query.order_by(order, User.id).offset((page - 1) * page_size).limit(page_size))),
        "total": db.scalar(count) or 0,
        "page": page,
        "page_size": page_size,
    }


@users.post("", response_model=UserView, status_code=201)
def create_user(data: UserCreate, db: DbDep, actor: CurrentUser) -> User:
    if db.scalar(select(User.id).where(func.lower(User.email) == data.email.lower())) is not None:
        raise api_error(409, "USER_DUPLICATE", "Cette adresse e-mail est déjà utilisée.")
    item = User(
        email=normalize_email(str(data.email)),
        full_name=data.full_name.strip(),
        password_hash=hash_password(data.password),
        role=role(db, data.role),
        is_active=True,
        must_change_password=data.must_change_password,
    )
    db.add(item)
    db.flush()
    audit(db, actor, "user.create", "user", item.id)
    db.commit()
    db.refresh(item)
    return item


@users.get("/{item_id}", response_model=UserView)
def get_user(item_id: int, db: DbDep) -> User:
    return user_or_404(db, item_id)


@users.put("/{item_id}", response_model=UserView)
def update_user(item_id: int, data: UserUpdate, db: DbDep, actor: CurrentUser) -> User:
    item = user_or_404(db, item_id)
    if item.id == actor.id and data.role != RoleName.ADMIN:
        raise api_error(409, "SELF_DEMOTION", "Vous ne pouvez pas retirer votre propre rôle administrateur.")
    if item.role.name == RoleName.ADMIN and data.role != RoleName.ADMIN:
        ensure_admin_survives(db, item)
    duplicate = db.scalar(select(User.id).where(func.lower(User.email) == str(data.email).lower(), User.id != item.id))
    if duplicate is not None:
        raise api_error(409, "USER_DUPLICATE", "Cette adresse e-mail est déjà utilisée.")
    item.email, item.full_name, item.role = (
        normalize_email(str(data.email)),
        data.full_name.strip(),
        role(db, data.role),
    )
    audit(db, actor, "user.update", "user", item.id)
    db.commit()
    db.refresh(item)
    return item


@users.post("/{item_id}/deactivate", response_model=UserView)
def deactivate_user(item_id: int, db: DbDep, actor: CurrentUser) -> User:
    item = user_or_404(db, item_id)
    if item.id == actor.id:
        raise api_error(409, "SELF_DEACTIVATION", "Vous ne pouvez pas désactiver votre propre compte.")
    ensure_admin_survives(db, item)
    item.is_active = False
    item.token_version += 1
    audit(db, actor, "user.deactivate", "user", item.id)
    db.commit()
    db.refresh(item)
    return item


@users.post("/{item_id}/activate", response_model=UserView)
def activate_user(item_id: int, db: DbDep, actor: CurrentUser) -> User:
    item = user_or_404(db, item_id)
    item.is_active = True
    audit(db, actor, "user.activate", "user", item.id)
    db.commit()
    db.refresh(item)
    return item


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=12, max_length=128)
    confirmation: str

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.confirmation:
            raise ValueError("La confirmation ne correspond pas.")
        if self.new_password == self.current_password:
            raise ValueError("Le nouveau mot de passe doit être différent.")
        return self


@profile.get("", response_model=UserView)
def read_profile(user: CurrentUser) -> User:
    return user


@profile.put("", response_model=UserView)
def update_profile(data: ProfileUpdate, db: DbDep, user: CurrentUser) -> User:
    user.full_name = data.full_name.strip()
    audit(db, user, "profile.update", "user", user.id)
    db.commit()
    db.refresh(user)
    return user


@profile.post("/change-password", status_code=204)
def change_password(data: PasswordChange, db: DbDep, user: CurrentUser) -> None:
    if not verify_password(data.current_password, user.password_hash):
        raise api_error(409, "INVALID_CURRENT_PASSWORD", "Le mot de passe actuel est incorrect.")
    user.password_hash = hash_password(data.new_password)
    user.must_change_password = False
    user.password_changed_at = datetime.now(UTC)
    user.token_version += 1
    audit(db, user, "profile.password_change", "user", user.id)
    db.commit()


class SettingsView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    organization_name: str
    currency: str
    timezone: str
    alert_horizon_days: int
    default_tax_rate: Decimal
    version: int
    updated_by_id: int | None
    updated_at: datetime


class SettingsUpdate(BaseModel):
    organization_name: str = Field(min_length=1, max_length=150)
    currency: str = Field(pattern="^[A-Z]{3}$")
    timezone: str = Field(min_length=1, max_length=80)
    alert_horizon_days: int = Field(ge=1, le=365)
    default_tax_rate: Decimal = Field(ge=0, le=100)
    version: int = Field(ge=1)


def settings_row(db: DbDep) -> OrganizationSettings:
    item = db.get(OrganizationSettings, 1)
    if item is None:
        item = OrganizationSettings(id=1)
        db.add(item)
        db.flush()
    return item


@organization.get("", response_model=SettingsView)
def get_settings(db: DbDep, user: CurrentUser) -> OrganizationSettings:
    return settings_row(db)


@organization.put("", response_model=SettingsView, dependencies=admin_only)
def update_settings(data: SettingsUpdate, db: DbDep, user: CurrentUser) -> OrganizationSettings:
    item = settings_row(db)
    if item.version != data.version:
        raise api_error(409, "SETTINGS_VERSION_CONFLICT", "Les paramètres ont été modifiés.")
    for key, value in data.model_dump(exclude={"version"}).items():
        setattr(item, key, value)
    item.version += 1
    item.updated_by_id = user.id
    audit(db, user, "settings.update", "organization_settings", item.id)
    db.commit()
    db.refresh(item)
    return item
