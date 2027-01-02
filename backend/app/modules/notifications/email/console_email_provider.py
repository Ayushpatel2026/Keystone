import logging

from app.modules.notifications.email.email_messages import EmailMessage
from app.modules.notifications.email.email_provider import EmailProvider

logger = logging.getLogger(__name__)


class ConsoleEmailProvider(EmailProvider):
    # This class in only to be used in development. The log contains working verification links.
    async def send(self, message: EmailMessage) -> None:
        logger.info("Email to %s\nSubject: %s\n\n%s", message.to, message.subject, message.body)
