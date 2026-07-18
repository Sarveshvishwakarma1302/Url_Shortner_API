"""User ORM model.

Original MERN equivalent:
    - BACKEND/src/models/user.model.js (Mongoose schema)

Field-for-field parity plus explicitly-scoped additions:
    - `role`               -> new, for future role-based access control
    - `reset_password_*`   -> new, backs the forgot/reset-password flow
    - `created_at`/`updated_at` -> new (original schema had no timestamps)

Password hashing itself is NOT done here (unlike the Mongoose `pre("save")`
hook, which hashed inline on the model). Hashing lives in
`app.core.security` and is called explicitly from the service layer —
keeping the ORM model a pure data mapper, per the Repository Pattern /
separation-of-concerns principle you asked for.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class UserRole(str, enum.Enum):
    """New: not present in the original schema. No endpoint enforces this
    yet (per confirmed scope) — the field and enum exist so role checks
    can be added later without another migration.
    """

    USER = "user"
    ADMIN = "admin"


class User(Base):
    """A registered account.

    Original default avatar and required name/email/password are preserved
    exactly. `password` is `select:False` in Mongoose (excluded from
    queries by default) — the SQLAlchemy equivalent of that access pattern
    is enforced at the schema layer (Pydantic response models simply never
    include `hashed_password`), since SQLAlchemy has no native "hidden
    column" concept the way Mongoose does.
    """

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)

    name: Mapped[str] = mapped_column(String(255), nullable=False)

    email: Mapped[str] = mapped_column(
        String(320), nullable=False, unique=True, index=True
    )

    # Original: `password`, required, select:false, bcrypt-hashed.
    # Renamed to `hashed_password` to make it self-documenting that this
    # column never stores plaintext.
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)

    # Original default: gravatar mystery-man placeholder.
    avatar: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        default="https://www.gravatar.com/avatar/00000000000000000000000000000000?d=mp",
    )

    # New: role-based access scaffold (confirmed scope — field only, unused today).
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, length=20),
        nullable=False,
        default=UserRole.USER,
    )

    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # New: forgot/reset-password support. Token is a random opaque string
    # (not the JWT itself) so it can be single-use and independently
    # invalidated/expired without touching the JWT signing secret.
    reset_password_token: Mapped[str | None] = mapped_column(
        String(255), nullable=True, unique=True, index=True
    )
    reset_password_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # New: original schema had no timestamps.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationship: one user -> many short urls.
    # cascade="all, delete-orphan" + FK ondelete="CASCADE" (see ShortUrl.user_id)
    # means deleting a user also deletes their owned short URLs at both the
    # ORM and DB level. The original Mongoose app had NO such cascade —
    # this is an explicit upgrade per your DATABASE requirements
    # ("Cascade Delete"), flagged here since it's new behavior.
    short_urls: Mapped[list["ShortUrl"]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid only
        return f"<User id={self.id} email={self.email!r} role={self.role}>"


# NOTE: `"ShortUrl"` above is a forward reference resolved lazily by
# SQLAlchemy's mapper registry — it does NOT require importing ShortUrl
# here. Both model modules are imported together in `app/models/__init__.py`
# before any mapper configuration happens, which is sufficient. Importing
# ShortUrl directly in this module would create a circular import with
# short_url.py (which needs to reference User the same way).
