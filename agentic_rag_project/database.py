import uuid
from datetime import datetime

from sqlalchemy import (
    create_engine, Column, String, Integer, Boolean,
    DateTime, Text, Float, JSON
)
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, nullable=False, index=True)
    username = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    role = Column(String, default="user")   # "user" | "admin"
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login_at = Column(DateTime, nullable=True)
    login_attempts = Column(Integer, default=0)


class Document(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, nullable=False, index=True)
    username = Column(String, nullable=False)
    original_filename = Column(String, nullable=False)
    stored_path = Column(String, nullable=False)
    file_type = Column(String, nullable=False)
    word_count = Column(Integer, default=0)
    chunk_count = Column(Integer, default=0)
    uploaded_at = Column(DateTime, default=datetime.utcnow)


class ConversationThread(Base):
    """A named chat thread. Lets a user keep multiple independent conversations
    instead of one single running history."""
    __tablename__ = "conversation_threads"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, nullable=False, index=True)
    title = Column(String, default="New Conversation")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, nullable=False, index=True)
    username = Column(String, nullable=False)
    thread_id = Column(String, nullable=True, index=True)
    query = Column(Text, nullable=False)
    tool_used = Column(String)
    tool_reasoning = Column(Text)
    answer = Column(Text)
    guardrail_passed = Column(Boolean, default=True)
    guardrail_violations = Column(JSON, default=list)
    execution_time_ms = Column(Float)
    model_used = Column(String)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String, primary_key=True)
    value = Column(Text, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow)


class LLMModel(Base):
    """Admin-managed catalog of selectable LLM models. Editable at runtime via
    the Settings UI — no redeploy needed to add or remove a model."""
    __tablename__ = "llm_models"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, unique=True, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    actor_user_id = Column(String, nullable=False)
    actor_username = Column(String, nullable=False)
    action = Column(String, nullable=False)
    target_user_id = Column(String, nullable=True)
    target_username = Column(String, nullable=True)
    detail = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)


_engine = None
_SessionLocal = None


def _migrate(engine):
    """create_all() only adds missing tables, not columns on existing ones —
    patch in columns added after a DB was first created."""
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    if "conversations" not in inspector.get_table_names():
        return
    existing_cols = {c["name"] for c in inspector.get_columns("conversations")}
    if "thread_id" not in existing_cols:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE conversations ADD COLUMN thread_id VARCHAR"))


def get_engine(db_url: str = "sqlite:///db_data/rag_platform.db"):
    global _engine, _SessionLocal
    if _engine is None:
        _engine = create_engine(db_url, connect_args={"check_same_thread": False})
        Base.metadata.create_all(_engine)
        _migrate(_engine)
        _SessionLocal = sessionmaker(bind=_engine)
    return _engine


def get_db():
    get_engine()
    return _SessionLocal()


def seed_defaults(db):
    """Seed default admin account and system settings on first run."""
    import os
    from auth import hash_password

    if not db.query(User).filter(User.role == "admin").first():
        admin = User(
            email=os.getenv("ADMIN_EMAIL", "admin@company.com"),
            username=os.getenv("ADMIN_USERNAME", "admin"),
            password_hash=hash_password(os.getenv("ADMIN_PASSWORD", "Admin@1234")),
            role="admin",
        )
        db.add(admin)

    # Seed the initial model catalog only once — after this, admins manage
    # the list from the Settings UI (add/remove) without a redeploy.
    if db.query(LLMModel).count() == 0:
        for name in ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "groq/compound-mini"]:
            db.add(LLMModel(name=name))

    defaults = {
        "llm_model": "openai/gpt-oss-20b",
        "max_queries_per_day": "100",
        "max_docs_per_user": "20",
        "max_file_size_mb": "10",
        "allow_registration": "true",
    }
    for k, v in defaults.items():
        if not db.query(SystemSetting).filter(SystemSetting.key == k).first():
            db.add(SystemSetting(key=k, value=v))

    db.commit()
