import streamlit as st

from auth import audit
from database import SystemSetting
import llm_config


def _get(db, key, default=""):
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    return row.value if row else default


def _save(db, key, value):
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if row:
        row.value = value
    else:
        db.add(SystemSetting(key=key, value=value))
    db.commit()


def _show_model_catalog(db, actor_id, actor_name):
    st.subheader("LLM Model Catalog")
    st.caption("Models added here become selectable by users on the Query page — no redeploy needed.")

    models = llm_config.get_available_models(db)

    with st.form("add_model_form", clear_on_submit=True):
        col1, col2 = st.columns([3, 1])
        new_model = col1.text_input(
            "Add a model",
            placeholder="e.g. openai/gpt-oss-120b",
            label_visibility="collapsed",
        )
        add_clicked = col2.form_submit_button("Add Model", use_container_width=True)
    if add_clicked and new_model.strip():
        llm_config.add_model(db, new_model.strip())
        audit(db, actor_id, actor_name, "ADD_LLM_MODEL", detail=f"model={new_model.strip()}")
        st.success(f"Added model: {new_model.strip()}")
        st.rerun()

    if not models:
        st.warning("No models configured. Add one above.")
        return

    default_model = llm_config.get_default_model(db)
    for name in models:
        c1, c2, c3 = st.columns([3, 1, 1])
        label = f"**{name}**" + ("  🟢 default" if name == default_model else "")
        c1.markdown(label)
        if name != default_model:
            if c2.button("Set Default", key=f"default_{name}"):
                llm_config.set_default_model(db, name)
                audit(db, actor_id, actor_name, "SET_DEFAULT_LLM_MODEL", detail=f"model={name}")
                st.rerun()
        if c3.button("Remove", key=f"remove_{name}"):
            llm_config.remove_model(db, name)
            audit(db, actor_id, actor_name, "REMOVE_LLM_MODEL", detail=f"model={name}")
            st.rerun()


def show(db):
    actor_id = st.session_state.user_id
    actor_name = st.session_state.username

    st.header("System Settings")
    st.caption("Changes take effect immediately for all new sessions.")

    _show_model_catalog(db, actor_id, actor_name)
    st.divider()

    with st.form("system_settings_form"):
        st.subheader("Usage Limits")
        max_q = st.number_input(
            "Max Queries per User per Day",
            min_value=1, max_value=10000,
            value=int(_get(db, "max_queries_per_day", "100")),
            help="Set to a high number to effectively disable the limit."
        )
        col1, col2 = st.columns(2)
        max_docs = col1.number_input(
            "Max Documents per User",
            min_value=1, max_value=1000,
            value=int(_get(db, "max_docs_per_user", "20")),
            help="Maximum number of files a single user can upload."
        )
        max_mb = col2.number_input(
            "Max File Size (MB)",
            min_value=1, max_value=500,
            value=int(_get(db, "max_file_size_mb", "10")),
            help="Maximum size of a single uploaded file."
        )

        st.subheader("Registration")
        allow_reg = st.checkbox(
            "Allow Public Self-Registration",
            value=_get(db, "allow_registration", "true") == "true",
            help="When disabled, only admins can create new accounts."
        )

        saved = st.form_submit_button("Save Settings", type="primary")

    if saved:
        _save(db, "max_queries_per_day", str(int(max_q)))
        _save(db, "max_docs_per_user", str(int(max_docs)))
        _save(db, "max_file_size_mb", str(int(max_mb)))
        _save(db, "allow_registration", "true" if allow_reg else "false")
        audit(db, actor_id, actor_name, "UPDATE_SETTINGS",
              detail=f"max_queries={int(max_q)}, max_docs={int(max_docs)}, max_file_mb={int(max_mb)}, allow_reg={allow_reg}")
        st.success("Settings saved successfully.")
