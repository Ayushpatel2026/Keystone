from collections.abc import AsyncIterator
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.main import create_app
from app.modules.courses.models import Course, CourseProgram


@pytest_asyncio.fixture
async def api(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    session.add(Course(code="SFWRENG 4G06", name="SE Capstone", program=CourseProgram.SE))
    await session.commit()

    app = create_app()

    async def use_test_session() -> AsyncSession:
        return session

    app.dependency_overrides[get_session] = use_test_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
    await app.state.engine.dispose()


async def register(api: AsyncClient, **overrides: Any) -> Response:
    student_body = {
        "email": "someone@mcmaster.ca",
        "password": "long-enough",
        "first_name": "Some",
        "last_name": "One",
        "role": "student",
        "course_code": "SFWRENG 4G06",
    }
    return await api.post("/auth/register", json=student_body | overrides)


async def test_mcmaster_student_can_register(api: AsyncClient) -> None:
    response = await register(api)

    assert response.status_code == 201
    assert response.json()["role"] == "student"
    assert response.json()["mac_id"] == "someone"


@pytest.mark.parametrize("email", ["a@example.com", "a@cs.mcmaster.ca", "a@notmcmaster.ca"])
async def test_student_needs_exact_mcmaster_domain(api: AsyncClient, email: str) -> None:
    assert (await register(api, email=email)).status_code == 422


@pytest.mark.parametrize(
    ("email", "expected_type"),
    [("prof@mcmaster.ca", "internal"), ("boss@example.com", "external")],
)
async def test_supervisor_type_set_based_on_email(
    api: AsyncClient, email: str, expected_type: str
) -> None:
    response = await register(
        api,
        email=email,
        role="supervisor",
    )

    body = response.json()
    assert response.status_code == 201
    assert body["supervisor_type"] == expected_type


@pytest.mark.parametrize(
    "email",
    ["prof@mcmaster.ca", "boss@example.com"],
)
async def test_all_supervisor_types_set_unverified(api: AsyncClient, email: str) -> None:
    response = await register(
        api,
        email=email,
        role="supervisor",
    )

    body = response.json()
    assert response.status_code == 201
    assert body["supervisor_verification_status"] == "unverified"


@pytest.mark.parametrize(
    ("email", "role"),
    [
        ("prof@mcmaster.ca", "supervisor"),
        ("boss@example.com", "supervisor"),
        ("student@mcmaster.ca", "student"),
    ],
)
async def test_cannot_set_fast_api_users_protected_fields(
    api: AsyncClient, email: str, role: str
) -> None:
    response = await register(
        api,
        email=email,
        role=role,
        is_superuser=True,
        is_verified=True,
    )

    body = response.json()
    assert response.status_code == 201
    assert body["is_superuser"] is False
    assert body["is_verified"] is False


@pytest.mark.parametrize("role", ["ta", "instructor"])
async def test_staff_cannot_self_register(api: AsyncClient, role: str) -> None:
    assert (await register(api, role=role)).status_code == 422


async def test_unknown_course_is_rejected(api: AsyncClient) -> None:
    assert (await register(api, course_code="NOPE 1")).status_code == 422


async def test_short_password_is_rejected(api: AsyncClient) -> None:
    assert (await register(api, password="1234567")).status_code == 400


async def test_duplicate_email_is_rejected(api: AsyncClient) -> None:
    await register(api)

    assert (await register(api, email="SOMEONE@mcmaster.ca")).status_code == 400
