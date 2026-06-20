from pathlib import Path
import pandas as pd

from src.storage import load_parquet, save_parquet

# Uma linha por ativo por mês
COLUNAS_POSICOES = [
    "cliente",
    "mes_referencia",
    "fonte",
    "instituicao",
    "classe",
    "ativo",
    "benef_tributario",
    "saldo_inicial",
    "saldo_final",
]

# Uma linha por evento de aporte ou resgate
COLUNAS_FLUXOS = [
    "cliente",
    "mes_referencia",
    "instituicao",
    "ativo",
    "data",
    "tipo",
    "valor",
]


def carregar_posicoes() -> pd.DataFrame:
    return load_parquet("posicoes.parquet", COLUNAS_POSICOES)


def carregar_fluxos() -> pd.DataFrame:
    return load_parquet("fluxos.parquet", COLUNAS_FLUXOS)


def salvar_posicoes(df: pd.DataFrame) -> None:
    save_parquet(df, "posicoes.parquet")


def salvar_fluxos(df: pd.DataFrame) -> None:
    save_parquet(df, "fluxos.parquet")


def adicionar_posicoes(df_novo: pd.DataFrame) -> None:
    """Acrescenta posições à base, sobrescrevendo se a chave já existir."""
    chave = ["cliente", "mes_referencia", "ativo"]
    df = pd.concat([carregar_posicoes(), df_novo], ignore_index=True)
    df = df.drop_duplicates(subset=chave, keep="last")
    salvar_posicoes(df)


def adicionar_fluxos(df_novo: pd.DataFrame) -> None:
    """Acrescenta fluxos à base, evitando duplicatas exatas."""
    chave = ["cliente", "mes_referencia", "ativo", "data", "tipo", "valor"]
    df = pd.concat([carregar_fluxos(), df_novo], ignore_index=True)
    df = df.drop_duplicates(subset=chave, keep="last")
    salvar_fluxos(df)


def clientes_disponiveis() -> list[str]:
    df = carregar_posicoes()
    return sorted(df["cliente"].unique().tolist()) if not df.empty else []
