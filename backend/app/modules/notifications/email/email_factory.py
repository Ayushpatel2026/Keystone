from app.core.config import get_settings
from app.modules.notifications.email.console_email_provider import ConsoleEmailProvider
from app.modules.notifications.email.email_provider import EmailProvider


def get_email_provider() -> EmailProvider:
    # To add a new email vendor, implement EmailProvider and add a case here.
    settings = get_settings()

    match settings.email_provider:
        case "console":
            if settings.environment == "production":
                raise RuntimeError("The console email provider can't be used in production")
            return ConsoleEmailProvider()
        case _:
            raise RuntimeError(f"Unknown email provider: {settings.email_provider}")
