import uuid

from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, enum_column
from app.modules.users.models.User import (
    SupervisorType,
    SupervisorVerificationStatus,
    UserRole,
    _role_constraints,
)


class Supervisor(Base):
    __tablename__ = "supervisors"

    __table_args__ = _role_constraints(UserRole.SUPERVISOR)

    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)

    role: Mapped[UserRole] = mapped_column(
        enum_column(UserRole, "user_role"),
        default=UserRole.SUPERVISOR,
        server_default=UserRole.SUPERVISOR.value,
    )

    supervisor_type: Mapped[SupervisorType] = mapped_column(
        enum_column(SupervisorType, "supervisor_type"),
        default=SupervisorType.EXTERNAL,
        server_default=SupervisorType.EXTERNAL.value,
    )

    verification_status: Mapped[SupervisorVerificationStatus] = mapped_column(
        enum_column(
            SupervisorVerificationStatus,
            "supervisor_verification_status",
        ),
        default=SupervisorVerificationStatus.UNVERIFIED,
        server_default=SupervisorVerificationStatus.UNVERIFIED.value,
    )
