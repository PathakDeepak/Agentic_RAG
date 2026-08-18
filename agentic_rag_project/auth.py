from datetime import datetime

import bcrypt

from database import User, AuditLog

MAX_ATTEMPTS = 5


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def authenticate(db, email: str, password: str):
    """Returns (user, error_str). error_str is None on success. Accepts email or username."""
    identifier = email.lower().strip()
    user = (
        db.query(User).filter(User.email == identifier).first()
        or db.query(User).filter(User.username == identifier).first()
    )
    if not user:
        return None, "Email or username not found."
    if not user.is_active:
        return None, "Account disabled. Contact your administrator."
    if user.login_attempts >= MAX_ATTEMPTS:
        return None, f"Account locked after {MAX_ATTEMPTS} failed attempts. Contact admin."
    if not verify_password(password, user.password_hash):
        user.login_attempts += 1
        db.commit()
        remaining = MAX_ATTEMPTS - user.login_attempts
        return None, f"Incorrect password. {remaining} attempt(s) remaining."
    user.login_attempts = 0
    user.last_login_at = datetime.utcnow()
    db.commit()
    return user, None


def register(db, email: str, username: str, password: str, role: str = "user"):
    """Returns (user, error_str)."""
    email = email.lower().strip()
    username = username.strip()
    if db.query(User).filter(User.email == email).first():
        return None, "Email already registered."
    if db.query(User).filter(User.username == username).first():
        return None, "Username already taken."
    if len(password) < 8:
        return None, "Password must be at least 8 characters."
    user = User(
        email=email,
        username=username,
        password_hash=hash_password(password),
        role=role,
    )
    db.add(user)
    db.commit()
    return user, None


def audit(db, actor_id: str, actor_username: str, action: str,
          target_id: str = None, target_username: str = None, detail: str = None):
    db.add(AuditLog(
        actor_user_id=actor_id,
        actor_username=actor_username,
        action=action,
        target_user_id=target_id,
        target_username=target_username,
        detail=detail,
    ))
    db.commit()
