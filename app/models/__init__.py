"""ORM models package.

All models are imported here (order matters only for readability, not
correctness -- SQLAlchemy resolves relationship() string references lazily
via the shared mapper registry) so that:

  1. `Base.metadata.create_all()` (app.core.database.init_db) sees every
     table.
  2. Alembic's `env.py` can `from app.models import Base` and autogenerate
     against the complete schema.
  3. Cross-model relationship string forward-references resolve correctly.
"""

from app.core.database import Base
from app.models.click_event import ClickEvent
from app.models.short_url import ShortUrl
from app.models.user import User, UserRole

__all__ = ["Base", "User", "UserRole", "ShortUrl", "ClickEvent"]
