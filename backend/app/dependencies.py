from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import RoleName, User
from app.security import decode_token

DbDep = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)


def get_current_user(db: DbDep, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    if not credentials:
        raise HTTPException(
            status_code=401, detail={"code": "AUTH_REQUIRED", "message": "Authentification requise.", "details": {}}
        )
    try:
        user_id, token_version = decode_token(credentials.credentials, "access")
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=401, detail={"code": "INVALID_TOKEN", "message": "Jeton invalide ou expiré.", "details": {}}
        ) from exc
    user = db.get(User, user_id)
    if not user or not user.is_active or user.archived_at is not None:
        raise HTTPException(
            status_code=401, detail={"code": "USER_INACTIVE", "message": "Compte indisponible.", "details": {}}
        )
    if user.token_version != token_version:
        raise HTTPException(
            status_code=401, detail={"code": "INVALID_TOKEN", "message": "Session révoquée.", "details": {}}
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: RoleName):
    def check(user: CurrentUser) -> User:
        if user.role.name not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "FORBIDDEN",
                    "message": "Permission insuffisante.",
                    "details": {"required": [r.value for r in roles]},
                },
            )
        return user

    return check
