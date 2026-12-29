import enum
import uuid

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, enum_column
from app.modules.users.models.User import (
    UserRole,
    _role_constraints,
)


class EnrollmentStatus(enum.StrEnum):
    # self declared upon registration, but not verified with an enrollment list
    UNCONFIRMED = "unconfirmed"
    ENROLLED = "enrolled"
    # flagged for review as mismatch detected between enrollment list and self-declared enrollment
    FLAGGED = "flagged"


class Student(Base):
    # A Student profile is separate from the shared User identity.
    __tablename__ = "students"

    # Enforces that this profile belongs to a User whose role is student.
    __table_args__ = _role_constraints(UserRole.STUDENT)

    # Using user_id as the primary key ensures one Student profile
    # per User rather than generating a separate profile identifier.
    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)

    # Role is duplicated intentionally for the composite FK constraint.
    role: Mapped[UserRole] = mapped_column(
        enum_column(UserRole, "user_role"),
        default=UserRole.STUDENT,
        server_default=UserRole.STUDENT.value,
    )

    enrollment_status: Mapped[EnrollmentStatus] = mapped_column(
        enum_column(EnrollmentStatus, "enrollment_status"),
        default=EnrollmentStatus.UNCONFIRMED,
        server_default=EnrollmentStatus.UNCONFIRMED.value,
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses.id"),
        index=True,
    )
