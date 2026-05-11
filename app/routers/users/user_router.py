from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.db.config.session import SessionDep
from app.deps import get_current_admin, get_current_user, require_self_or_admin
from app.models.users.User import User
from app.schemas.users.user_create import UserCreate
from app.schemas.users.user_out import UserOut
from app.schemas.users.user_update import UserUpdate
from app.services.user_service import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    DuplicateUserError,
    ForbiddenFieldUpdateError,
    create_user,
    delete_user,
    get_user_by_id,
    list_users,
    update_user,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user_route(body: UserCreate, session: SessionDep):
    try:
        return create_user(session, body)
    except DuplicateUserError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.get("/me", response_model=UserOut)
def get_current_user_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("", response_model=list[UserOut])
def list_users_route(
    session: SessionDep,
    _admin: User = Depends(get_current_admin),
    skip: Annotated[int, Query(ge=0, description="Rows to skip")] = 0,
    limit: Annotated[
        int,
        Query(
            ge=1,
            le=MAX_PAGE_SIZE,
            description=f"Page size (max {MAX_PAGE_SIZE})",
        ),
    ] = DEFAULT_PAGE_SIZE,
):
    return list_users(session, skip=skip, limit=limit)


@router.get("/{user_id}", response_model=UserOut)
def get_user_route(
    user_id: int,
    session: SessionDep,
    current_user: User = Depends(get_current_user),
):
    require_self_or_admin(user_id, current_user)
    user = get_user_by_id(session, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_user_route(
    user_id: int,
    body: UserUpdate,
    session: SessionDep,
    current_user: User = Depends(get_current_user),
):
    require_self_or_admin(user_id, current_user)
    try:
        user = update_user(session, user_id, body, actor=current_user)
    except DuplicateUserError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except ForbiddenFieldUpdateError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user_route(
    user_id: int,
    session: SessionDep,
    current_user: User = Depends(get_current_user),
):
    require_self_or_admin(user_id, current_user)
    if not delete_user(session, user_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
