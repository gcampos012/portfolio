import streamlit as st
import pandas as pd

from src.auth import proteger
from src.extrator_santander import processar_pdf_bytes
from src.dados import adicionar_posicoes, adicionar_fluxos, clientes_disponiveis

st.set_page_config(page_title="Importar PDF", layout="wide")
proteger()
st.title("Importar Extrato PDF — Santander")

# ---------------------------------------------------------------------------
# Seleção de cliente
# ---------------------------------------------------------------------------
clientes = clientes_disponiveis()
opcoes = clientes if clientes else ["antonia_rana"]

col_c, _ = st.columns([2, 5])
cliente = col_c.selectbox("Cliente", opcoes)

st.divider()

# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------
uploaded_files = st.file_uploader(
    "Selecione um ou mais PDFs do extrato Santander Select",
    type="pdf",
    accept_multiple_files=True,
    help="Você pode arrastar múltiplos arquivos de uma vez.",
)

if not uploaded_files:
    st.info("Aguardando arquivos...")
    st.stop()

# ---------------------------------------------------------------------------
# Preview e confirmação por arquivo
# ---------------------------------------------------------------------------
for uploaded in uploaded_files:
    with st.expander(f"**{uploaded.name}**", expanded=True):
        try:
            df_pos, df_flx = processar_pdf_bytes(uploaded.getvalue(), cliente)
        except Exception as e:
            st.error(f"Erro ao processar: {e}")
            continue

        if df_pos.empty:
            st.warning("Nenhuma posição extraída deste PDF.")
            continue

        mes = df_pos["mes_referencia"].iloc[0]
        st.caption(f"Mês de referência detectado: **{mes}**")

        col_a, col_b = st.columns(2)

        with col_a:
            st.markdown("**Posições**")
            df_preview = df_pos[["ativo", "saldo_inicial", "saldo_final"]].copy()
            df_preview["saldo_inicial"] = df_preview["saldo_inicial"].map("R$ {:,.2f}".format)
            df_preview["saldo_final"] = df_preview["saldo_final"].map("R$ {:,.2f}".format)
            df_preview.columns = ["Ativo", "Saldo Inicial", "Saldo Final"]
            st.dataframe(df_preview, hide_index=True, use_container_width=True)

        with col_b:
            if df_flx.empty:
                st.markdown("**Aportes / Resgates**")
                st.caption("Nenhum fluxo identificado neste PDF.")
            else:
                st.markdown("**Aportes / Resgates**")
                df_flx_preview = df_flx[["ativo", "data", "tipo", "valor"]].copy()
                df_flx_preview["valor"] = df_flx_preview["valor"].map("R$ {:,.2f}".format)
                df_flx_preview.columns = ["Ativo", "Data", "Tipo", "Valor"]
                st.dataframe(df_flx_preview, hide_index=True, use_container_width=True)

        key_salvar = f"salvar_{uploaded.name}"
        key_ok = f"ok_{uploaded.name}"

        if st.session_state.get(key_ok):
            st.success(f"Salvo: {len(df_pos)} posição(ões) para {mes}.")
        else:
            if st.button(f"Salvar {uploaded.name}", key=key_salvar, type="primary"):
                adicionar_posicoes(df_pos)
                adicionar_fluxos(df_flx)
                st.session_state[key_ok] = True
                st.cache_data.clear()
                st.rerun()
