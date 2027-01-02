import logging
from abc import ABC, abstractmethod

from app.modules.notifications.email.email_messages import EmailMessage

logger = logging.getLogger(__name__)


class EmailProvider(ABC):
    @abstractmethod
    async def send(self, message: EmailMessage) -> None:
        """Send one email. Raise EmailDeliveryError on failure."""
