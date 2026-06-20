import pandas as pd
from src.dados import carregar_posicoes, carregar_fluxos
from src.calculos import (
    calcular_retorno_por_ativo,
    calcular_retorno_portfolio,
    acumular,
)


def _filtrar(df: pd.DataFrame, cliente: str, inicio: str, fim: str) -> pd.DataFrame:
    return df[
        (df["cliente"] == cliente)
        & (df["mes_referencia"] >= inicio)
        & (df["mes_referencia"] <= fim)
    ]


def kpis(cliente: str, inicio: str, fim: str) -> dict:
    """
    Retorna os 6 KPIs do cabeçalho do relatório.
    inicio/fim no formato YYYY-MM.
    """
    df_pos = _filtrar(carregar_posicoes(), cliente, inicio, fim)
    df_flx = _filtrar(carregar_fluxos(), cliente, inicio, fim)
    df_mensal = calcular_retorno_portfolio(df_pos, df_flx)

    ultimo_mes = df_mensal.iloc[-1]
    retornos = df_mensal["retorno_md"].dropna()
    cdi = df_mensal["cdi_mensal"].dropna()
    ipca = df_mensal["ipca_mensal"].dropna()

    rent_acum = acumular(retornos)
    cdi_acum = acumular(cdi)
    ipca_acum = acumular(ipca)

    return {
        "patrimonio_atual": ultimo_mes["patrimonio"],
        "rentabilidade_acumulada": rent_acum,
        "cdi_acumulado": cdi_acum,
        "pct_cdi_entregue": rent_acum / cdi_acum if cdi_acum != 0 else None,
        "lucro_contabil_total": df_mensal["lucro"].sum(),
        "ipca_acumulado": ipca_acum,
    }


def evolucao_mensal(cliente: str, inicio: str, fim: str) -> pd.DataFrame:
    """Tabela de evolução mensal: patrimônio, lucro, retorno, CDI, diferença, % CDI."""
    df_pos = _filtrar(carregar_posicoes(), cliente, inicio, fim)
    df_flx = _filtrar(carregar_fluxos(), cliente, inicio, fim)
    return calcular_retorno_portfolio(df_pos, df_flx)


def composicao_por_classe(cliente: str, mes: str) -> pd.DataFrame:
    """Composição por classe do mês especificado com retorno ponderado."""
    df_pos = carregar_posicoes()
    df_flx = carregar_fluxos()

    df_mes = df_pos[(df_pos["cliente"] == cliente) & (df_pos["mes_referencia"] == mes)]
    df_flx_mes = df_flx[(df_flx["cliente"] == cliente) & (df_flx["mes_referencia"] == mes)]

    df_ativos = calcular_retorno_por_ativo(df_mes, df_flx_mes)
    total = df_ativos["saldo_final"].sum()

    df_ativos["peso"] = df_ativos["saldo_final"] / total

    return (
        df_ativos.groupby("classe")
        .apply(
            lambda g: pd.Series({
                "saldo_atual": g["saldo_final"].sum(),
                "pct_carteira": g["saldo_final"].sum() / total,
                "n_ativos": len(g),
                "retorno_ponderado": (g["retorno_md"] * g["peso"]).sum(),
            })
        )
        .reset_index()
    )


def posicoes_individuais(cliente: str, mes: str) -> pd.DataFrame:
    """Posições individuais do mês com retorno bruto e equivalente (gross-up)."""
    df_pos = carregar_posicoes()
    df_flx = carregar_fluxos()

    df_mes = df_pos[(df_pos["cliente"] == cliente) & (df_pos["mes_referencia"] == mes)]
    df_flx_mes = df_flx[(df_flx["cliente"] == cliente) & (df_flx["mes_referencia"] == mes)]

    df_ativos = calcular_retorno_por_ativo(df_mes, df_flx_mes)
    total = df_ativos["saldo_final"].sum()
    df_ativos["pct_carteira"] = df_ativos["saldo_final"] / total

    colunas = [
        "ativo", "classe", "benef_tributario",
        "saldo_final", "pct_carteira",
        "retorno_md", "retorno_eq",
    ]
    return df_ativos[colunas].sort_values("saldo_final", ascending=False).reset_index(drop=True)
