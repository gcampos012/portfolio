"""
Migra o histórico manual da Antônia Rana (Excel) para as bases parquet.

Como o Excel tem Aportes/Retiradas como totais mensais sem datas exatas,
os fluxos são registrados no dia 15 de cada mês (convenção mid-month).
"""
from datetime import date
from pathlib import Path

import pandas as pd

from src.dados import adicionar_posicoes, adicionar_fluxos

EXCEL_PATH = Path(
    r"C:\Users\Gabriel Campos\Desktop\Planilhas de Investimento"
    r"\Clientes 2026\Família Rana\Antonia_Rana_2026.xlsx"
)
CLIENTE = "antonia_rana"

# Normaliza os valores com problema de encoding no console
CLASSE_MAP = {
    "PÓSFIXADO": "PÓSFIXADO",
    "INFLAÇÃO": "INFLAÇÃO",
    "PRÉ-FIXADO": "PRÉ-FIXADO",
    "MULTIMERCADO": "MULTIMERCADO",
    "ALTERNATIVO": "ALTERNATIVO",
    "RENDA VARIÁVEL - LOCAL": "RENDA VARIÁVEL - LOCAL",
    "RENDA VARIÁVEL - INTERNACIONAL": "RENDA VARIÁVEL - INTERNACIONAL",
}


def _normalizar_classe(valor: str) -> str:
    return CLASSE_MAP.get(str(valor).strip().upper(), str(valor).strip())


def migrar():
    df = pd.read_excel(EXCEL_PATH, sheet_name="BASE_ORIGINAL", engine="openpyxl")

    # mes_referencia no formato YYYY-MM
    df["mes_referencia"] = pd.to_datetime(df["Mes"]).dt.strftime("%Y-%m")

    # benef_tributario: "SIM" → True
    df["benef_tributario"] = df["Benef_Tribut"].str.strip().str.upper() == "SIM"

    # ---- POSIÇÕES ----
    df_pos = pd.DataFrame({
        "cliente":          CLIENTE,
        "mes_referencia":   df["mes_referencia"],
        "fonte":            "manual",
        "instituicao":      df["Instituicao"].str.strip().str.upper(),
        "classe":           df["Classe"].str.strip().apply(_normalizar_classe),
        "ativo":            df["Ativo"].str.strip(),
        "benef_tributario": df["benef_tributario"],
        "saldo_inicial":    df["Saldo_Inicial"].fillna(0.0),
        "saldo_final":      df["Saldo_Final"].fillna(0.0),
    })

    # ---- FLUXOS ----
    # Aportes e Retiradas são totais mensais → dia 15 como convenção
    registros_flx = []

    for _, row in df.iterrows():
        ano, mes = int(row["mes_referencia"][:4]), int(row["mes_referencia"][5:])
        dia_ref = date(ano, mes, 15)

        if pd.notna(row["Aportes"]) and row["Aportes"] > 0:
            registros_flx.append({
                "cliente":        CLIENTE,
                "mes_referencia": row["mes_referencia"],
                "instituicao":    row["Instituicao"].strip().upper(),
                "ativo":          row["Ativo"].strip(),
                "data":           dia_ref,
                "tipo":           "APORTE",
                "valor":          float(row["Aportes"]),
            })

        if pd.notna(row["Retiradas"]) and row["Retiradas"] < 0:
            registros_flx.append({
                "cliente":        CLIENTE,
                "mes_referencia": row["mes_referencia"],
                "instituicao":    row["Instituicao"].strip().upper(),
                "ativo":          row["Ativo"].strip(),
                "data":           dia_ref,
                "tipo":           "RESGATE",
                "valor":          float(row["Retiradas"]),
            })

    df_flx = pd.DataFrame(registros_flx)

    # Salvar
    adicionar_posicoes(df_pos)
    adicionar_fluxos(df_flx)

    print(f"OK - {len(df_pos)} posicoes migradas")
    print(f"OK - {len(df_flx)} fluxos migrados")
    print(f"  Periodo: {df_pos['mes_referencia'].min()} -> {df_pos['mes_referencia'].max()}")
    print(f"  Ativos unicos: {df_pos['ativo'].nunique()}")
    print(f"\nAportes migrados:  R$ {df_flx[df_flx['tipo']=='APORTE']['valor'].sum():,.2f}")
    print(f"Resgates migrados: R$ {df_flx[df_flx['tipo']=='RESGATE']['valor'].abs().sum():,.2f}")


if __name__ == "__main__":
    migrar()
