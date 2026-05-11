import datetime

from pydantic import BaseModel, EmailStr


class UserOut(BaseModel):
    id: int
    username: str
    email: EmailStr | None
    is_active: bool
    is_admin: bool
    created_at: datetime.datetime

    model_config = {"from_attributes": True}
