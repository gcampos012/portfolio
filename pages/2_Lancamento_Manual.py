import streamlit as st
import pandas as pd
from datetime import date

from src.auth import proteger
from src.dados import adicionar_posicoes, adicionar_fluxos, clientes_disponiveis

st.set_page_config(page_title="Lançamento Manual", layout="wide")
proteger()
st.title("Lançamento Manual de Posições")

CLASSES = [
    "PÓSFIXADO",
    "INFLAÇÃO",
    "PRÉ-FIXADO",
    "MULTIMERCADO",
    "ALTERNATIVO",
    "RENDA VARIÁVEL - LOCAL",
    "RENDA VARIÁVEL - INTERNACIONAL",
]

# ---------------------------------------------------------------------------
# Estado da sessão
# ---------------------------------------------------------------------------
if "form_counter" not in st.session_state:
    st.session_state.form_counter = 0
if "buffer_pos" not in st.session_state:
    st.session_state.buffer_pos: list[dict] = []
if "buffer_flx" not in st.session_state:
    st.session_state.buffer_flx: list[dict] = []


# ---------------------------------------------------------------------------
# Cabeçalho: mês e cliente
# ---------------------------------------------------------------------------
col1, col2, _ = st.columns([2, 2, 3])
mes_ref = col1.text_input(
    "Mês de referência (YYYY-MM)",
    value=date.today().strftime("%Y-%m"),
    placeholder="2026-06",
)
clientes = clientes_disponiveis()
opcoes = clientes if clientes else ["antonia_rana"]
cliente = col2.selectbox("Cliente", opcoes)

if not mes_ref or len(mes_ref) != 7 or mes_ref[4] != "-":
    st.error("Formato inválido. Use YYYY-MM (ex: 2026-06).")
    st.stop()

st.divider()

# ---------------------------------------------------------------------------
# Formulário de ativo
# ---------------------------------------------------------------------------
st.subheader("Novo ativo")

n = st.session_state.form_counter

with st.form(f"form_ativo_{n}", clear_on_submit=True):
    col_a, col_b = st.columns(2)
    ativo = col_a.text_input("Nome do ativo *")
    instituicao = col_b.text_input("Instituição *")

    col_c, col_d = st.columns([3, 1])
    classe = col_c.selectbox("Classe *", CLASSES)
    benef = col_d.checkbox("Benefício tributário")

    col_e, col_f = st.columns(2)
    saldo_ini = col_e.number_input(
        "Saldo inicial — BMV (R$)", min_value=0.0, value=0.0, format="%.2f"
    )
    saldo_fin = col_f.number_input(
        "Saldo final — EMV (R$)", min_value=0.0, value=0.0, format="%.2f"
    )

    st.markdown("**Aportes / Resgates do mês** *(opcional)*")
    st.caption(
        "Clique em ➕ para adicionar linhas. Informe a data exata de cada movimentação."
    )

    df_cf_vazio = pd.DataFrame({
        "data": pd.Series(dtype="object"),
        "tipo": pd.Series(dtype="str"),
        "valor": pd.Series(dtype="float64"),
    })

    df_cf = st.data_editor(
        df_cf_vazio,
        column_config={
            "data": st.column_config.DateColumn("Data", required=True),
            "tipo": st.column_config.SelectboxColumn(
                "Tipo", options=["APORTE", "RESGATE"], required=True
            ),
            "valor": st.column_config.NumberColumn(
                "Valor (R$)", min_value=0.0, format="R$ %.2f", required=True
            ),
        },
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key=f"editor_cf_{n}",
    )

    submitted = st.form_submit_button("Adicionar à lista", type="primary")

if submitted:
    erros = []
    if not ativo.strip():
        erros.append("Informe o nome do ativo.")
    if not instituicao.strip():
        erros.append("Informe a instituição.")
    if saldo_fin == 0.0 and saldo_ini == 0.0:
        erros.append("Saldo inicial e saldo final não podem ser ambos zero.")

    if erros:
        for e in erros:
            st.error(e)
    else:
        st.session_state.buffer_pos.append({
            "cliente": cliente,
            "mes_referencia": mes_ref,
            "fonte": "manual",
            "instituicao": instituicao.strip().upper(),
            "classe": classe,
            "ativo": ativo.strip(),
            "benef_tributario": benef,
            "saldo_inicial": saldo_ini,
            "saldo_final": saldo_fin,
        })

        df_cf_valido = df_cf.dropna(subset=["data", "tipo", "valor"])
        for _, row in df_cf_valido.iterrows():
            st.session_state.buffer_flx.append({
                "cliente": cliente,
                "mes_referencia": mes_ref,
                "instituicao": instituicao.strip().upper(),
                "ativo": ativo.strip(),
                "data": row["data"],
                "tipo": row["tipo"],
                "valor": float(row["valor"]) * (-1 if row["tipo"] == "RESGATE" else 1),
            })

        st.session_state.form_counter += 1
        st.rerun()

# ---------------------------------------------------------------------------
# Lista acumulada
# ---------------------------------------------------------------------------
if st.session_state.buffer_pos:
    st.divider()
    st.subheader(f"Ativos na fila — {mes_ref}")

    df_buf = pd.DataFrame(st.session_state.buffer_pos)
    df_exibir = df_buf[["ativo", "instituicao", "classe", "benef_tributario", "saldo_inicial", "saldo_final"]].copy()
    df_exibir["saldo_inicial"] = df_exibir["saldo_inicial"].map("R$ {:,.2f}".format)
    df_exibir["saldo_final"] = df_exibir["saldo_final"].map("R$ {:,.2f}".format)
    df_exibir["benef_tributario"] = df_exibir["benef_tributario"].map({True: "SIM", False: "NÃO"})
    df_exibir.columns = ["Ativo", "Instituição", "Classe", "Ben. Trib.", "Saldo Inicial", "Saldo Final"]
    st.dataframe(df_exibir, hide_index=True, use_container_width=True)

    if st.session_state.buffer_flx:
        df_flx_buf = pd.DataFrame(st.session_state.buffer_flx)
        df_flx_exibir = df_flx_buf[["ativo", "data", "tipo", "valor"]].copy()
        df_flx_exibir["valor"] = df_flx_exibir["valor"].map("R$ {:,.2f}".format)
        df_flx_exibir.columns = ["Ativo", "Data", "Tipo", "Valor"]
        with st.expander("Fluxos na fila"):
            st.dataframe(df_flx_exibir, hide_index=True, use_container_width=True)

    col_save, col_cancel, _ = st.columns([2, 2, 5])

    if col_save.button("Salvar tudo", type="primary"):
        df_pos_novo = pd.DataFrame(st.session_state.buffer_pos)
        adicionar_posicoes(df_pos_novo)
        if st.session_state.buffer_flx:
            df_flx_novo = pd.DataFrame(st.session_state.buffer_flx)
            adicionar_fluxos(df_flx_novo)
        st.session_state.buffer_pos = []
        st.session_state.buffer_flx = []
        st.cache_data.clear()
        st.success(f"{len(df_pos_novo)} ativo(s) salvos para {mes_ref}.")
        st.rerun()

    if col_cancel.button("Limpar fila"):
        st.session_state.buffer_pos = []
        st.session_state.buffer_flx = []
        st.rerun()
