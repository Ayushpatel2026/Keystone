import logging
import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi_users import BaseUserManager, UUIDIDMixin, exceptions, schemas
from fastapi_users.db import SQLAlchemyUserDatabase
from fastapi_users.password import PasswordHelper
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import get_settings
from app.modules.auth.db import get_user_db
from app.modules.notifications.email.email_factory import get_email_provider
from app.modules.notifications.email.email_messages import EmailDeliveryError, verification_email
from app.modules.notifications.email.email_provider import EmailProvider
from app.modules.users.models import User

password_helper = PasswordHelper(PasswordHash((Argon2Hasher(),)))
MIN_PASSWORD_LENGTH = 8

logger = logging.getLogger(__name__)
EmailProviderDep = Annotated[EmailProvider, Depends(get_email_provider)]

# Reusable dependency, same pattern as SessionDep in database.py.
UserDbDep = Annotated[SQLAlchemyUserDatabase[User, uuid.UUID], Depends(get_user_db)]


class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    verification_token_lifetime_seconds = 60 * 60 * 24

    def __init__(
        self,
        user_db: SQLAlchemyUserDatabase[User, uuid.UUID],
        password_helper: PasswordHelper,
        email_provider: EmailProvider,
    ) -> None:
        super().__init__(user_db, password_helper)
        self.email_provider = email_provider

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

    async def on_after_register(self, user: User, request: Request | None = None) -> None:
        # request_verify is provided by BaseUserManager and calls our
        # on_after_request_verify function below
        await self.request_verify(user, request)

    async def on_after_request_verify(
        self, user: User, token: str, request: Request | None = None
    ) -> None:
        try:
            await self.email_provider.send(verification_email(user.email, token))
        except EmailDeliveryError:
            # The account already exists, so don't fail the request. The user can resend.
            logger.exception("Could not send verification email to user %s", user.id)


async def get_user_manager(
    user_db: UserDbDep, email_provider: EmailProviderDep
) -> AsyncIterator[UserManager]:
    yield UserManager(user_db, password_helper, email_provider)


# FastAPI dependency alias that resolves the UserManager instance.
# Annotated allows FastAPI to interpret the Depends metadata while
# keeping the type as UserManager for static type checking.
UserManagerDep = Annotated[
    UserManager,
    Depends(get_user_manager),
]
