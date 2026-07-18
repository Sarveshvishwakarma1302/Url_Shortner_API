"""Generic base repository.

No direct MERN equivalent — the original dao/ files each hand-rolled their
own Mongoose queries with no shared base. This class factors out the
handful of truly generic operations (get-by-id, delete, commit/refresh
plumbing) so `UserRepository` and `ShortUrlRepository` only implement
what's actually domain-specific, per the DRY/SOLID instructions.

Repositories are intentionally "dumb": they only translate between the
ORM and the database. No business rules, no validation, no exceptions
about business meaning (e.g. "email already taken") — that belongs in
the service layer, which is what actually replaces the old
controller-plus-dao logic.
"""

import uuid
from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """Shared CRUD primitives for a single ORM model."""

    def __init__(self, session: AsyncSession, model: type[ModelType]) -> None:
        self.session = session
        self.model = model

    async def get_by_id(self, entity_id: uuid.UUID) -> ModelType | None:
        return await self.session.get(self.model, entity_id)

    async def add(self, entity: ModelType) -> ModelType:
        self.session.add(entity)
        await self.session.flush()
        await self.session.refresh(entity)
        return entity

    async def delete(self, entity: ModelType) -> None:
        await self.session.delete(entity)
        await self.session.flush()

    async def count(self) -> int:
        from sqlalchemy import func

        result = await self.session.execute(select(func.count()).select_from(self.model))
        return result.scalar_one()
