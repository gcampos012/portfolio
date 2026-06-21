import streamlit as st
import pandas as pd

from src.auth import proteger
from src.dados import clientes_disponiveis, carregar_posicoes
from src.relatorio import kpis, evolucao_mensal, composicao_por_classe, posicoes_individuais

st.set_page_config(
    page_title="Portfolio",
    layout="wide",
    initial_sidebar_state="expanded",
)

proteger()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
st.sidebar.title("Portfolio")

clientes = clientes_disponiveis()
if not clientes:
    st.warning("Nenhum cliente cadastrado.")
    st.info("Use o menu lateral → **Importar PDF** ou **Lançamento Manual** para começar.")
    st.stop()

cliente = st.sidebar.selectbox("Cliente", clientes)

meses_disponiveis = sorted(
    carregar_posicoes()
    .query(f"cliente == '{cliente}'")["mes_referencia"]
    .unique()
    .tolist()
)

col1, col2 = st.sidebar.columns(2)
inicio = col1.selectbox("De", meses_disponiveis, index=0)
fim = col2.selectbox("Até", meses_disponiveis, index=len(meses_disponiveis) - 1)
ultimo_mes = meses_disponiveis[-1]

# ---------------------------------------------------------------------------
# Cabeçalho
# ---------------------------------------------------------------------------
nome_cliente = cliente.replace("_", " ").title()
st.title(f"Relatório de Performance — {nome_cliente}")
st.caption(f"Período: {inicio} até {fim}  |  Último mês: {ultimo_mes}")

metricas = kpis(cliente, inicio, fim)

col1, col2, col3 = st.columns(3)
col1.metric("Patrimônio Atual", f"R$ {metricas['patrimonio_atual']:,.2f}")
col2.metric("Rentabilidade Acumulada", f"{metricas['rentabilidade_acumulada']:.2%}")
col3.metric("CDI Acumulado", f"{metricas['cdi_acumulado']:.2%}")

col4, col5, col6 = st.columns(3)
col4.metric("% do CDI Entregue", f"{metricas['pct_cdi_entregue']:.2%}" if metricas["pct_cdi_entregue"] else "—")
col5.metric("Lucro Contábil Total", f"R$ {metricas['lucro_contabil_total']:,.2f}")
col6.metric("IPCA Acumulado", f"{metricas['ipca_acumulado']:.2%}")

st.divider()

# ---------------------------------------------------------------------------
# Evolução mensal
# ---------------------------------------------------------------------------
st.subheader("Evolução Mensal do Portfólio")

df_mensal = evolucao_mensal(cliente, inicio, fim)

st.bar_chart(df_mensal.set_index("mes_referencia")["patrimonio"])

df_exibir = df_mensal.copy()
df_exibir["patrimonio"] = df_exibir["patrimonio"].map("R$ {:,.2f}".format)
df_exibir["lucro"] = df_exibir["lucro"].map("R$ {:,.2f}".format)
df_exibir["retorno_md"] = df_exibir["retorno_md"].map("{:.2%}".format)
df_exibir["cdi_mensal"] = df_exibir["cdi_mensal"].map("{:.2%}".format)
df_exibir["diferenca_pp"] = df_exibir["diferenca_pp"].map("{:.2f} pp".format)
df_exibir["pct_cdi"] = df_exibir["pct_cdi"].map("{:.2%}".format)
df_exibir.columns = ["Mês", "Patrimônio", "Lucro", "Retorno", "CDI", "Diferença (pp)", "% do CDI", "IPCA"]

st.dataframe(df_exibir, use_container_width=True, hide_index=True)

st.divider()

# ---------------------------------------------------------------------------
# Composição por classe e posições individuais
# ---------------------------------------------------------------------------
col_a, col_b = st.columns(2)

with col_a:
    st.subheader("Composição por Classe")
    df_classe = composicao_por_classe(cliente, ultimo_mes)
    df_classe["saldo_atual"] = df_classe["saldo_atual"].map("R$ {:,.2f}".format)
    df_classe["pct_carteira"] = df_classe["pct_carteira"].map("{:.1%}".format)
    df_classe["retorno_ponderado"] = df_classe["retorno_ponderado"].map("{:.2%}".format)
    df_classe.columns = ["Classe", "Saldo Atual", "% Carteira", "Nº Ativos", "Retorno Pond."]
    st.dataframe(df_classe, use_container_width=True, hide_index=True)

with col_b:
    st.subheader("Posições Individuais")
    df_pos = posicoes_individuais(cliente, ultimo_mes)
    df_pos["saldo_final"] = df_pos["saldo_final"].map("R$ {:,.2f}".format)
    df_pos["pct_carteira"] = df_pos["pct_carteira"].map("{:.1%}".format)
    df_pos["retorno_md"] = df_pos["retorno_md"].map("{:.2%}".format)
    df_pos["retorno_eq"] = df_pos["retorno_eq"].map("{:.2%}".format)
    df_pos["benef_tributario"] = df_pos["benef_tributario"].map({True: "SIM", False: "NÃO"})
    df_pos.columns = ["Ativo", "Classe", "Ben. Trib.", "Saldo Atual", "% Carteira", "Retorno Bruto", "Retorno Eq."]
    st.dataframe(df_pos, use_container_width=True, hide_index=True)
