"""
Proteção por senha para apps públicos na Streamlit Community Cloud.

A senha fica em st.secrets["auth"]["senha"].

- Na nuvem (Drive configurado) a senha é OBRIGATÓRIA: se não estiver
  definida, o acesso é bloqueado — nunca exposto sem proteção.
- Rodando localmente sem secrets, o acesso é liberado (desenvolvimento).
"""
import streamlit as st


def proteger() -> None:
    """Bloqueia a página até que a senha correta seja informada."""
    try:
        em_nuvem = "gcp_service_account" in st.secrets
    except Exception:
        em_nuvem = False

    try:
        senha_correta = st.secrets["auth"]["senha"]
    except Exception:
        senha_correta = None

    if senha_correta is None:
        if em_nuvem:
            st.error(
                "Acesso bloqueado: a senha não está configurada. "
                "Defina [auth] senha nos secrets do app."
            )
            st.stop()
        return  # execução local sem secret → libera para desenvolvimento

    if st.session_state.get("autenticado"):
        return

    st.title("🔒 Acesso restrito")
    senha = st.text_input("Senha", type="password")
    if not senha:
        st.stop()
    if senha == senha_correta:
        st.session_state["autenticado"] = True
        st.rerun()
    else:
        st.error("Senha incorreta.")
        st.stop()
