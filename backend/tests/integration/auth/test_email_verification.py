import re
from typing import Any

import pytest
from httpx import AsyncClient, Response

from app.modules.auth.manager import UserManager

EMAIL = "someone@mcmaster.ca"
PASSWORD = "long-enough"


async def register(api: AsyncClient) -> Response:
    body = {
        "email": EMAIL,
        "password": PASSWORD,
        "first_name": "Some",
        "last_name": "One",
        "role": "student",
        "course_code": "SFWRENG 4G06",
    }
    return await api.post("/auth/register", json=body)


async def login(api: AsyncClient) -> Response:
    return await api.post("/auth/login", data={"username": EMAIL, "password": PASSWORD})


async def resend(api: AsyncClient, email: str = EMAIL) -> Response:
    return await api.post("/auth/request-verify-token", json={"email": email})


async def verify(api: AsyncClient, token: str) -> Response:
    return await api.post("/auth/verify", json={"token": token})


def token_from(outbox: Any) -> str:
    # the most recently sent email will always be last in list of sent messages
    match = re.search(r"token=(\S+)", outbox.sent[-1].body)
    assert match
    # return the raw token string so tests can use it for verification
    return match.group(1)


async def test_registration_sends_link(api: AsyncClient, outbox: Any) -> None:
    await register(api)

    assert len(outbox.sent) == 1
    assert outbox.sent[0].to == EMAIL
    assert token_from(outbox)


async def test_login_only_works_after_verification(api: AsyncClient, outbox: Any) -> None:
    await register(api)

    blocked = await login(api)
    assert blocked.status_code == 400
    assert blocked.json()["detail"] == "LOGIN_USER_NOT_VERIFIED"

    assert (await verify(api, token_from(outbox))).status_code == 200
    assert (await login(api)).status_code == 200


async def test_resend_sends_another_link(api: AsyncClient, outbox: Any) -> None:
    await register(api)

    assert (await resend(api)).status_code == 202
    assert len(outbox.sent) == 2


async def test_resend_does_not_reveal_accounts(api: AsyncClient, outbox: Any) -> None:
    assert (await resend(api, "nobody@mcmaster.ca")).status_code == 202
    assert outbox.sent == []


async def test_link_not_sent_for_verified_accounts(api: AsyncClient, outbox: Any) -> None:
    await register(api)
    await verify(api, token_from(outbox))

    assert (await resend(api)).status_code == 202
    assert len(outbox.sent) == 1


async def test_bad_token_is_rejected(api: AsyncClient) -> None:
    assert (await verify(api, "not-a-token")).status_code == 400


async def test_expired_token_is_rejected(
    api: AsyncClient, outbox: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(UserManager, "verification_token_lifetime_seconds", -1)
    await register(api)

    assert (await verify(api, token_from(outbox))).status_code == 400


async def test_email_failure_does_not_fail_registration(api: AsyncClient, outbox: Any) -> None:
    outbox.fail = True

    assert (await register(api)).status_code == 201
