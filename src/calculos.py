import calendar
from datetime import date
from functools import lru_cache

import pandas as pd
from bcb import sgs

IR_LONGO_PRAZO = 0.15  # alíquota para ativos com prazo > 720 dias


# ---------------------------------------------------------------------------
# Modified Dietz
# ---------------------------------------------------------------------------

def _peso(cf_date: date, mes_ref: str) -> float:
    ano, mes = int(mes_ref[:4]), int(mes_ref[5:])
    cd = calendar.monthrange(ano, mes)[1]
    d_i = (cf_date - date(ano, mes, 1)).days
    return (cd - d_i) / cd


def modified_dietz(
    bmv: float,
    emv: float,
    cfs: list[tuple[date, float]],
    mes_ref: str,
) -> float | None:
    """
    R = (EMV − BMV − ΣCF) / (BMV + Σ(CF_i × W_i))
    Retorna None se não houver capital alocado no período.
    """
    cf_total = sum(v for _, v in cfs)
    denominador = bmv + sum(v * _peso(d, mes_ref) for d, v in cfs)
    if denominador == 0:
        return None
    return (emv - bmv - cf_total) / denominador


# ---------------------------------------------------------------------------
# Gross-up (retorno equivalente)
# ---------------------------------------------------------------------------

def gross_up(retorno: float, benef_tributario: bool, ir: float = IR_LONGO_PRAZO) -> float:
    """
    Converte o retorno de um ativo isento para o equivalente tributável.
    Permite comparação justa com ativos que pagam IR.
    """
    if benef_tributario:
        return retorno / (1 - ir)
    return retorno


# ---------------------------------------------------------------------------
# BCB — CDI e IPCA
# ---------------------------------------------------------------------------

@lru_cache(maxsize=32)
def _cdi_mensal(inicio: str, fim: str) -> pd.Series:
    """Série de CDI % a.m. entre duas datas (YYYY-MM-DD)."""
    df = sgs.get({"cdi": 4391}, start=inicio, end=fim)
    return df["cdi"] / 100


@lru_cache(maxsize=32)
def _ipca_mensal(inicio: str, fim: str) -> pd.Series:
    """Série de IPCA % a.m. entre duas datas (YYYY-MM-DD)."""
    df = sgs.get({"ipca": 433}, start=inicio, end=fim)
    return df["ipca"] / 100


def cdi_para_periodo(meses: list[str]) -> pd.Series:
    """Retorna CDI mensal indexado por mes_referencia (YYYY-MM)."""
    inicio = meses[0] + "-01"
    fim = meses[-1] + "-28"
    serie = _cdi_mensal(inicio, fim).copy()
    serie.index = pd.to_datetime(serie.index).strftime("%Y-%m")
    return serie


def ipca_para_periodo(meses: list[str]) -> pd.Series:
    """Retorna IPCA mensal indexado por mes_referencia (YYYY-MM)."""
    inicio = meses[0] + "-01"
    fim = meses[-1] + "-28"
    serie = _ipca_mensal(inicio, fim).copy()
    serie.index = pd.to_datetime(serie.index).strftime("%Y-%m")
    return serie


def acumular(retornos: pd.Series) -> float:
    """Retorno acumulado de uma série de retornos mensais."""
    return float((1 + retornos.dropna()).prod() - 1)


# ---------------------------------------------------------------------------
# Cálculo de retornos sobre as bases
# ---------------------------------------------------------------------------

def calcular_retorno_por_ativo(
    df_pos: pd.DataFrame,
    df_fluxos: pd.DataFrame,
) -> pd.DataFrame:
    """
    Junta posições e fluxos, calcula Modified Dietz e gross-up por ativo/mês.
    Retorna df_pos com colunas adicionais: rendimento, retorno_md, retorno_eq.
    """
    df = df_pos.copy()

    resultados = []
    for _, row in df.iterrows():
        chave = (row["cliente"], row["mes_referencia"], row["ativo"])
        mask = (
            (df_fluxos["cliente"] == chave[0])
            & (df_fluxos["mes_referencia"] == chave[1])
            & (df_fluxos["ativo"] == chave[2])
        )
        cfs = list(zip(df_fluxos.loc[mask, "data"], df_fluxos.loc[mask, "valor"]))

        bmv = row["saldo_inicial"]
        emv = row["saldo_final"]
        rendimento = emv - bmv - sum(v for _, v in cfs)
        retorno_md = modified_dietz(bmv, emv, cfs, row["mes_referencia"])
        retorno_eq = gross_up(retorno_md, row["benef_tributario"]) if retorno_md is not None else None

        resultados.append({
            **row.to_dict(),
            "rendimento": rendimento,
            "retorno_md": retorno_md,
            "retorno_eq": retorno_eq,
        })

    return pd.DataFrame(resultados)


def calcular_retorno_portfolio(
    df_pos: pd.DataFrame,
    df_fluxos: pd.DataFrame,
) -> pd.DataFrame:
    """
    Modified Dietz consolidado do portfólio por mês.
    Retorna uma linha por mes_referencia com: patrimônio, lucro, retorno, CDI, IPCA.
    """
    meses = sorted(df_pos["mes_referencia"].unique())
    cdi = cdi_para_periodo(meses)
    ipca = ipca_para_periodo(meses)

    resultados = []
    for mes in meses:
        pos_mes = df_pos[df_pos["mes_referencia"] == mes]
        cf_mes = df_fluxos[df_fluxos["mes_referencia"] == mes]

        bmv = pos_mes["saldo_inicial"].sum()
        emv = pos_mes["saldo_final"].sum()
        cfs = list(zip(cf_mes["data"], cf_mes["valor"]))
        lucro = emv - bmv - sum(v for _, v in cfs)
        retorno_md = modified_dietz(bmv, emv, cfs, mes)

        resultados.append({
            "mes_referencia": mes,
            "patrimonio": emv,
            "lucro": lucro,
            "retorno_md": retorno_md,
            "cdi_mensal": cdi.get(mes),
            "ipca_mensal": ipca.get(mes),
        })

    df_result = pd.DataFrame(resultados)
    df_result["diferenca_pp"] = df_result["retorno_md"] - df_result["cdi_mensal"]
    df_result["pct_cdi"] = df_result["retorno_md"] / df_result["cdi_mensal"]
    return df_result
