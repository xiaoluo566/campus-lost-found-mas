import sqlite3

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.domain.entities import UserEntity
from app.domain.interfaces import IUserRepository
from app.schemas.auth_schema import LoginRequest, LoginResponse, RegisterRequest, UserDTO


class AuthService:
    def __init__(self, users: IUserRepository, db: Session, settings: Settings) -> None:
        self._users = users
        self._db = db
        self._settings = settings

    def register(self, request: RegisterRequest) -> UserEntity:
        user = UserEntity(
            student_no=request.student_no,
            email=request.email,
            username=request.username,
            password_hash=hash_password(request.password.get_secret_value()),
        )
        try:
            created = self._users.create(user)
            self._db.commit()
        except IntegrityError as exc:
            self._db.rollback()
            if getattr(exc.orig, "sqlite_errorcode", None) != sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                raise
            raise AppError(409, "学号或邮箱已注册") from exc
        except SQLAlchemyError:
            self._db.rollback()
            raise
        return created

    def login(self, request: LoginRequest) -> LoginResponse:
        account = request.account.lower() if "@" in request.account else request.account
        user = self._users.get_by_account(account)
        password = request.password.get_secret_value()
        if user is None:
            # Preserve the same PBKDF2 cost for unknown accounts and incorrect passwords.
            hash_password(password)
            raise AppError(401, "账号或密码错误")
        if not verify_password(password, user.password_hash):
            raise AppError(401, "账号或密码错误")
        dto = UserDTO.model_validate(user)
        return LoginResponse(access_token=create_access_token(dto.id, self._settings), user=dto)

    def authenticate(self, token: str) -> UserEntity:
        user_id = decode_access_token(token, self._settings)
        user = self._users.get_by_id(user_id)
        if user is None:
            raise AppError(401, "登录凭证无效或已过期")
        return user
