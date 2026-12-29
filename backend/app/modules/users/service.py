import uuid
from typing import Any

from sqlalchemy import exists, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.courses.service import get_course_by_code, normalize_course_code
from app.modules.users.models import (
    TA,
    EnrollmentStatus,
    InstructorCourse,
    Student,
    Supervisor,
    SupervisorType,
    SupervisorVerificationStatus,
    User,
    UserRole,
)

MCMASTER_DOMAIN = "mcmaster.ca"


class CourseNotFoundError(Exception):
    # Raised when a registration references a course that doesn't exist.
    pass


class RegistrationConflictError(Exception):
    # Raised when the email or student number already exists.
    pass


class RegistrationNotAllowedError(Exception):
    # Raised when the email address cannot register for the requested role
    pass


def _is_mcmaster_email(email: str) -> bool:
    # exact domain match
    return email.rpartition("@")[2].lower() == MCMASTER_DOMAIN


async def get_users(
    session: AsyncSession,
    role: UserRole | None = None,
    course_id: uuid.UUID | None = None,
) -> list[User]:

    stmt = select(User).order_by(User.last_name, User.first_name)

    if role is not None:
        stmt = stmt.where(User.role == role)

    if course_id is not None:
        stmt = stmt.where(
            or_(
                exists().where(
                    Student.user_id == User.id,
                    Student.course_id == course_id,
                ),
                exists().where(
                    TA.user_id == User.id,
                    TA.course_id == course_id,
                ),
                exists().where(
                    InstructorCourse.instructor_id == User.id,
                    InstructorCourse.course_id == course_id,
                ),
            )
        )

    return list((await session.scalars(stmt)).all())


async def build_user(session: AsyncSession, data: dict[str, Any]) -> User:

    # Remove role-specific registration fields before constructing User.
    data = dict(data)

    # course code is the only field that generic User does not have
    course_code = data.pop("course_code", None)

    user = User(**data)

    is_mcmaster_email = _is_mcmaster_email(user.email)

    if is_mcmaster_email:
        user.mac_id = user.email.rpartition("@")[0]

    match UserRole(data["role"]):
        case UserRole.STUDENT:
            if not is_mcmaster_email:
                raise RegistrationNotAllowedError("Students must use a mcmaster.ca email.")

            normalized_code = normalize_course_code(course_code)
            course = await get_course_by_code(session, normalized_code)

            if course is None:
                raise CourseNotFoundError("This course does not exist.")

            # TODO - once enrollment module is implemented check if this student has already been
            #  imported to this class and update enrollment status accordingly
            user.student = Student(
                course_id=course.id,
                enrollment_status=EnrollmentStatus.UNCONFIRMED,
            )

        case UserRole.SUPERVISOR:
            user.supervisor = Supervisor(
                supervisor_type=(
                    SupervisorType.INTERNAL if is_mcmaster_email else SupervisorType.EXTERNAL
                ),
                verification_status=SupervisorVerificationStatus.UNVERIFIED,
            )

        case _:
            raise RegistrationNotAllowedError("This role cannot be self registered.")

    return user


async def create_user_with_profile(
    session: AsyncSession,
    data: dict[str, Any],
) -> User:

    user = await build_user(session, data)
    session.add(user)

    try:
        await session.flush()

        user_id = user.id

        await session.commit()

    except IntegrityError as exc:
        await session.rollback()
        raise RegistrationConflictError("Database violation occurred during registration") from exc

    # Re-query to populate relationships needed for API serialization.
    result = await session.execute(
        select(User)
        .where(User.id == user_id)  # type: ignore[arg-type]
        .execution_options(populate_existing=True)
    )

    return result.scalar_one()
