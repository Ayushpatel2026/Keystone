import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from fastapi_users import BaseUserManager, UUIDIDMixin, exceptions, schemas
from fastapi_users.db import SQLAlchemyUserDatabase
from fastapi_users.password import PasswordHelper
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import get_settings
from app.modules.auth.db import get_user_db
from app.modules.users.models import User

password_helper = PasswordHelper(PasswordHash((Argon2Hasher(),)))
MIN_PASSWORD_LENGTH = 8

# Reusable dependency, same pattern as SessionDep in database.py.
UserDbDep = Annotated[SQLAlchemyUserDatabase[User, uuid.UUID], Depends(get_user_db)]


class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    @property
    def reset_password_token_secret(self) -> str:  # type: ignore[override]
        return get_settings().secret_key

    @property
    def verification_token_secret(self) -> str:  # type: ignore[override]
        return get_settings().secret_key

    async def validate_password(self, password: str, user: schemas.BaseUserCreate | User) -> None:
        if len(password) < MIN_PASSWORD_LENGTH:
            raise exceptions.InvalidPasswordException(
                reason=f"Password must be at least {MIN_PASSWORD_LENGTH} characters"
            )


async def get_user_manager(user_db: UserDbDep) -> AsyncIterator[UserManager]:
    yield UserManager(user_db, password_helper)


# FastAPI dependency alias that resolves the UserManager instance.
# Annotated allows FastAPI to interpret the Depends metadata while
# keeping the type as UserManager for static type checking.
UserManagerDep = Annotated[
    UserManager,
    Depends(get_user_manager),
]
