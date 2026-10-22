import hashlib
import hmac
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


class User:
    def __init__(
        self, username: str, email: str, role: str = "user", active: bool = True
    ):
        self.username = username
        self.email = email
        self.role = role
        self.active = active
        self.__password_hash = None
        self.__password_salt = None

    def set_password(self, password: str) -> None:

        self.__password_salt = os.urandom(16)

        self.__password_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), self.__password_salt, 100_000
        )

    def check_password(self, password: str) -> bool:

        if not self.__password_hash or not self.__password_salt:
            return False

        test_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), self.__password_salt, 100_000
        )

        return hmac.compare_digest(self.__password_hash, test_hash)

    @property
    def email(self) -> str:

        return self._email

    @email.setter
    def email(self, value: str):

        pattern = r"^[a-zA-Z][a-zA-Z0-9_]{3,63}@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"

        if not re.match(pattern, value):
            raise ValueError(f"Некоректний формат email: {value}")

        self._email = value

        def __str__(self) -> str:
            status = "Active" if self.active else "Inactive"
            return f"User({self.username}, {self.email}, Role: {self.role}, Status: {status})"


class Admin(User):
    def __init__(
        self,
        username: str,
        email: str,
        active: bool = True,
        permissions: set | None = None,
    ):

        super().__init__(username, email, role="admin", active=active)

        self.permissions = permissions if permissions is not None else set()

    def grant_permission(self, permission: str) -> None:

        self.permissions.add(permission)

    def revoke_permission(self, permission: str) -> None:

        self.permissions.discard(permission)

    def has_permission(self, permission: str) -> bool:

        return permission in self.permissions

    def __str__(self) -> str:

        base_str = super().__str__()
        return f"{base_str} | Permissions: {self.permissions}"


class Session:
    def __init__(self, ip: str):
        self.ip = ip
        now = datetime.now(UTC)
        self.login_time = now
        self.last_activity = now

    def touch(self) -> None:
        self.last_activity = datetime.now(UTC)

    def is_active(self, timeout_sec: int) -> bool:
        if timeout_sec <= 0:
            return False

        elapsed = datetime.now(UTC) - self.last_activity

        return elapsed <= timedelta(seconds=timeout_sec)


@dataclass
class LogEntry:
    timestamp: datetime
    username: str
    action: str


class AuditLog:
    def __init__(self):
        self.logs: list[LogEntry] = []

    def add_log(self, username: str, action: str) -> None:

        self.logs.append(
            LogEntry(timestamp=datetime.now(UTC), username=username, action=action)
        )

    def show_all(self) -> None:
        for log in self.logs:
            print(
                f"[{log.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}] {log.username}: {log.action}"
            )


SESSION_TIMEOUT_SEC = 900


class UserAccount:
    def __init__(self, user: User, audit_log: AuditLog = None):
        self.user = user
        self.session = None
        self.audit_log = audit_log if audit_log else AuditLog()

    def login(self, username: str, password: str, ip: str) -> bool:

        if not self.user.active or self.user.username != username:
            self.audit_log.add_log(username, "login_failure")
            return False

        if self.user.check_password(password):
            self.session = Session(ip)
            self.session.touch()
            self.audit_log.add_log(self.user.username, "login_success")
            return True

        self.audit_log.add_log(username, "login_failure")
        return False

    def is_authenticated(self) -> bool:
        return bool(self.session and self.session.is_active(SESSION_TIMEOUT_SEC))

    def logout(self) -> None:
        if self.session:
            self.session = None
            self.audit_log.add_log(self.user.username, "logout")

    def __getitem__(self, key: str):
        if key == "user":
            return self.user
        elif key == "session":
            return self.session
        elif key == "audit_log":
            return self.audit_log
        raise KeyError(f"Доступ до ключа '{key}' заборонено або ключ не існує.")

    def __setitem__(self, key: str, value):
        if key == "user":
            if not isinstance(value, User):
                raise TypeError("Очікується об'єкт типу User.")
            self.user = value
        elif key == "session":
            if not isinstance(value, Session) and value is not None:
                raise TypeError("Очікується об'єкт типу Session або None.")
            self.session = value
        else:
            raise KeyError(f"Зміна атрибута '{key}' заборонена.")
