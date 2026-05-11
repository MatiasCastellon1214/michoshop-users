from typing import Annotated

from fastapi import Depends
from sqlmodel import Session

from app.db.config import database


def get_session():
    with Session(database.engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
