"""User repository.

Original MERN equivalent:
    - BACKEND/src/dao/user.dao.js

    findUserByEmail(email)          -> get_by_email
    findUserByEmailByPassword(email)-> get_by_email
        (Mongoose needed a separate `.select('+password')` call because
        the schema marks `password` select:false by default; SQLAlchemy
        has no such concept, so both original functions collapse into
        one `get_by_email` here — the "hide password from responses"
        behavior is instead enforced by `UserRead` never including
        `hashed_password`, see app/schemas/user.py)
    findUserById(id)                -> get_by_id  (inherited from BaseRepository)
    createUser(name, email, password) -> create
    getAllUserUrlsDao(id)           -> MOVED to ShortUrlRepository.get_by_user_id,
        since it queries the ShortUrl table, not User. The original app
        placed it in user.dao.js, which mixed concerns across
        collections — this is a straightforward, low-risk cleanup.
"""

from sqlalchemy import select

from app.models.user import User
from app.repositories.base_repository import BaseRepository


class UserRepository(BaseRepository[User]):
    def __init__(self, session) -> None:
        super().__init__(session, User)

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_by_reset_token(self, token: str) -> User | None:
        """New: backs the reset-password flow (no MERN equivalent)."""
        result = await self.session.execute(
            select(User).where(User.reset_password_token == token)
        )
        return result.scalar_one_or_none()

    async def create(self, *, name: str, email: str, hashed_password: str) -> User:
        """Create and persist a new user.

        Note: password hashing itself does NOT happen here (it did, inline,
        in the original Mongoose `pre("save")` hook). The caller (the
        service layer) is responsible for passing an already-hashed
        password — see app/core/security.py + app/services/auth_service.py.
        This keeps the repository a pure data-access layer.
        """
        user = User(name=name, email=email, hashed_password=hashed_password)
        return await self.add(user)
