from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session
from app.main import create_app
from app.modules.courses.models import Course, CourseProgram
from app.modules.notifications.email.email_factory import get_email_provider
from app.modules.notifications.email.email_messages import EmailDeliveryError, EmailMessage
from app.modules.notifications.email.email_provider import EmailProvider


class FakeEmailProvider(EmailProvider):
    def __init__(self) -> None:
        self.sent: list[EmailMessage] = []
        self.fail = False

    async def send(self, message: EmailMessage) -> None:
        if self.fail:
            raise EmailDeliveryError("Fake Email Provider is Down")
        self.sent.append(message)


@pytest.fixture
def outbox() -> FakeEmailProvider:
    return FakeEmailProvider()


@pytest_asyncio.fixture
async def api(
    session: AsyncSession, outbox: FakeEmailProvider, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[AsyncClient]:
    # CI sets no secret key, and JWT tokens need one.
    monkeypatch.setattr(get_settings(), "secret_key", "test-secret-key-at-least-32-bytes-long")

    # registration of students requires a course
    session.add(Course(code="SFWRENG 4G06", name="SE Capstone", program=CourseProgram.SE))
    await session.commit()

    app = create_app()

    async def use_test_session() -> AsyncSession:
        return session

    app.dependency_overrides[get_session] = use_test_session
    app.dependency_overrides[get_email_provider] = lambda: outbox
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
    await app.state.engine.dispose()
