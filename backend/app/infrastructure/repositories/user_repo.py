from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.domain.entities import UserEntity
from app.domain.enums import UserRole
from app.domain.interfaces import IUserRepository
from app.infrastructure.orm_models import UserORM


def _entity(row: UserORM) -> UserEntity:
    return UserEntity(
        id=row.id,
        student_no=row.student_no,
        email=row.email,
        username=row.username,
        password_hash=row.password_hash,
        role=UserRole(row.role),
        reputation_score=row.reputation_score,
        created_at=row.created_at,
    )


class UserRepository(IUserRepository):
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: int) -> UserEntity | None:
        row = self.db.get(UserORM, user_id)
        return _entity(row) if row else None

    def get_by_account(self, account: str) -> UserEntity | None:
        row = self.db.scalar(
            select(UserORM).where(or_(UserORM.student_no == account, UserORM.email == account))
        )
        return _entity(row) if row else None

    def create(self, user: UserEntity) -> UserEntity:
        row = UserORM(
            student_no=user.student_no,
            email=user.email,
            username=user.username,
            password_hash=user.password_hash,
            role=user.role,
            reputation_score=user.reputation_score,
        )
        self.db.add(row)
        self.db.flush()
        return _entity(row)
