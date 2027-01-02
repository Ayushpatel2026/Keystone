from dataclasses import dataclass
from urllib.parse import urlencode

from app.core.config import get_settings


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    body: str


class EmailDeliveryError(Exception):
    # Providers raise this so callers do not need to depend on a vendor's exceptions.
    pass


def verification_email(to: str, token: str) -> EmailMessage:
    link = f"{get_settings().frontend_url}/verify-email?{urlencode({'token': token})}"

    return EmailMessage(
        to=to,
        subject="Verify your Keystone email",
        body=(
            f"Verify your email to activate your account:\n\n{link}\n\n"
            "This link expires in 24 hours. "
            "If you didn't create this account, ignore this email."
        ),
    )
