"""Single source of truth for which LLM models are selectable and which is default.

Backed entirely by the database (LLMModel + SystemSetting tables) so admins can
add/remove models or change the default from the Settings UI without a redeploy.
"""
from database import LLMModel, SystemSetting

_FALLBACK_MODEL = "openai/gpt-oss-20b"


def get_available_models(db) -> list[str]:
    """Models admins have enabled, in the order they were added."""
    rows = (
        db.query(LLMModel)
        .filter(LLMModel.is_active == True)  # noqa: E712
        .order_by(LLMModel.created_at)
        .all()
    )
    return [r.name for r in rows]


def get_default_model(db) -> str:
    """The admin-configured default model, falling back to the first available
    model, and finally to a hardcoded last-resort if the catalog is empty."""
    models = get_available_models(db)
    row = db.query(SystemSetting).filter(SystemSetting.key == "llm_model").first()
    if row and row.value in models:
        return row.value
    return models[0] if models else _FALLBACK_MODEL


def set_default_model(db, name: str) -> None:
    row = db.query(SystemSetting).filter(SystemSetting.key == "llm_model").first()
    if row:
        row.value = name
    else:
        db.add(SystemSetting(key="llm_model", value=name))
    db.commit()


def add_model(db, name: str) -> None:
    name = name.strip()
    if not name:
        raise ValueError("Model name cannot be empty")
    existing = db.query(LLMModel).filter(LLMModel.name == name).first()
    if existing:
        existing.is_active = True
    else:
        db.add(LLMModel(name=name))
    db.commit()


def remove_model(db, name: str) -> None:
    row = db.query(LLMModel).filter(LLMModel.name == name).first()
    if row:
        db.delete(row)
        db.commit()