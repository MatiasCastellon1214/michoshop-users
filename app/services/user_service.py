from sqlmodel import Session, col, select

from app.core.security import hash_password, verify_password
from app.models.users.User import User
from app.schemas.users.user_create import UserCreate
from app.schemas.users.user_update import UserUpdate

MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 50

_ADMIN_ONLY_FIELDS = frozenset({"is_admin", "is_active"})


class DuplicateUserError(Exception):
    """Username or email already exists."""


class ForbiddenFieldUpdateError(Exception):
    """Non-admin attempted to change is_admin or is_active."""


def _username_taken(session: Session, username: str, exclude_user_id: int | None = None) -> bool:
    stmt = select(User.id).where(User.username == username)
    if exclude_user_id is not None:
        stmt = stmt.where(col(User.id) != exclude_user_id)
    return session.exec(stmt).first() is not None


def _email_taken(session: Session, email: str, exclude_user_id: int | None = None) -> bool:
    stmt = select(User.id).where(User.email == email)
    if exclude_user_id is not None:
        stmt = stmt.where(col(User.id) != exclude_user_id)
    return session.exec(stmt).first() is not None


def authenticate_user(session: Session, username: str, password: str) -> User | None:
    user = session.exec(select(User).where(User.username == username)).first()
    if user is None:
        return None
    if not verify_password(password, user.password):
        return None
    if not user.is_active:
        return None
    return user


def create_user(session: Session, data: UserCreate) -> User:
    if _username_taken(session, data.username):
        raise DuplicateUserError("Username already registered")
    if _email_taken(session, data.email):
        raise DuplicateUserError("Email already registered")

    user = User(
        username=data.username,
        email=data.email,
        password=hash_password(data.password),
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def list_users(session: Session, *, skip: int = 0, limit: int = DEFAULT_PAGE_SIZE) -> list[User]:
    capped = min(max(limit, 1), MAX_PAGE_SIZE)
    statement = select(User).order_by(User.id).offset(skip).limit(capped)
    return list(session.exec(statement).all())


def get_user_by_id(session: Session, user_id: int) -> User | None:
    return session.get(User, user_id)


def update_user(
    session: Session,
    user_id: int,
    data: UserUpdate,
    *,
    actor: User,
) -> User | None:
    user = session.get(User, user_id)
    if user is None:
        return None

    payload = data.model_dump(exclude_unset=True)
    if not payload:
        return user

    if not actor.is_admin and _ADMIN_ONLY_FIELDS & payload.keys():
        raise ForbiddenFieldUpdateError(
            "Only administrators may change is_active or is_admin",
        )

    if "username" in payload:
        if _username_taken(session, payload["username"], exclude_user_id=user_id):
            raise DuplicateUserError("Username already registered")

    if "email" in payload and payload["email"] is not None:
        if _email_taken(session, payload["email"], exclude_user_id=user_id):
            raise DuplicateUserError("Email already registered")

    if "password" in payload:
        raw = payload.pop("password")
        if raw is not None:
            payload["password"] = hash_password(raw)

    for key, value in payload.items():
        setattr(user, key, value)

    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def delete_user(session: Session, user_id: int) -> bool:
    user = session.get(User, user_id)
    if user is None:
        return False
    session.delete(user)
    session.commit()
    return True
