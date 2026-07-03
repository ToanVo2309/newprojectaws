from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User

security = HTTPBearer()


def _resolve_local_user(token: str, db: Session) -> User:
    """Auth local: JWT tự quản, sub = users.id."""
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def _resolve_cognito_user(token: str, db: Session) -> User:
    """Auth Cognito: verify token, map claim sub -> users.cognito_id.

    Tự tạo user row lần đầu (just-in-time provisioning) vì Cognito quản lý
    danh tính, DB chỉ giữ role/status tầng ứng dụng.
    """
    from app.auth.cognito import CognitoError, verify_token

    try:
        claims = verify_token(token)
    except CognitoError as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    cognito_sub = claims.get("sub")
    if not cognito_sub:
        raise HTTPException(status_code=401, detail="Invalid token")

    user = db.query(User).filter(User.cognito_id == cognito_sub).first()
    if not user:
        email = claims.get("email") or claims.get("username") or f"{cognito_sub}@cognito"
        user = User(
            cognito_id=cognito_sub,
            email=email,
            full_name=claims.get("name"),
            role="user",
            status="active",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    token = credentials.credentials
    try:
        if settings.auth_provider == "cognito":
            user = _resolve_cognito_user(token, db)
        else:
            user = _resolve_local_user(token, db)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    if user.status == "blocked":
        raise HTTPException(status_code=403, detail="User is blocked")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="User is not active")
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return current_user


def assert_owner_or_admin(resource_user_id, current_user: User) -> None:
    if current_user.role != "admin" and resource_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden")
