"""
Valida os cálculos do portfólio contra os valores conhecidos do relatório da Antônia Rana.
"""
import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))

import pandas as pd
from src.dados import carregar_posicoes, carregar_fluxos
from src.calculos import calcular_retorno_portfolio, acumular

# Valores do relatório (PDF) — fonte de verdade
GABARITO = {
    "2025-01": {"patrimonio": 330_207.98, "lucro":  3_680.58, "retorno":  0.0113, "cdi": 0.0101},
    "2025-02": {"patrimonio": 380_769.81, "lucro":  3_789.94, "retorno":  0.0101, "cdi": 0.0099},
    "2025-03": {"patrimonio": 384_647.67, "lucro":  3_877.86, "retorno":  0.0105, "cdi": 0.0096},
    "2025-04": {"patrimonio": 389_381.88, "lucro":  4_734.21, "retorno":  0.0129, "cdi": 0.0106},
    "2025-05": {"patrimonio": 391_013.17, "lucro":  4_554.89, "retorno":  0.0121, "cdi": 0.0114},
    "2025-06": {"patrimonio": 395_496.23, "lucro":  4_483.06, "retorno":  0.0118, "cdi": 0.0110},
    "2025-07": {"patrimonio": 359_667.33, "lucro":  4_591.30, "retorno":  0.0114, "cdi": 0.0128},
    "2025-08": {"patrimonio": 373_785.97, "lucro":  4_118.64, "retorno":  0.0113, "cdi": 0.0116},
    "2025-09": {"patrimonio": 378_216.94, "lucro":  4_430.97, "retorno":  0.0119, "cdi": 0.0122},
    "2025-10": {"patrimonio": 875_242.57, "lucro": 12_766.45, "retorno":  0.0165, "cdi": 0.0128},
    "2025-11": {"patrimonio": 881_451.30, "lucro": 10_628.06, "retorno":  0.0136, "cdi": 0.0105},
    "2025-12": {"patrimonio": 883_662.74, "lucro": 22_235.68, "retorno":  0.0289, "cdi": 0.0122},
    "2026-01": {"patrimonio": 893_202.43, "lucro": -7_263.96, "retorno": -0.0107, "cdi": 0.0116},
    "2026-02": {"patrimonio": 879_669.12, "lucro": -13_533.31,"retorno": -0.0186, "cdi": 0.0100},
    "2026-03": {"patrimonio": 912_253.78, "lucro": 12_584.66, "retorno":  0.0159, "cdi": 0.0121},
    "2026-04": {"patrimonio": 743_777.95, "lucro":-17_897.00, "retorno": -0.0383, "cdi": 0.0109},
    "2026-05": {"patrimonio": 891_676.28, "lucro":  5_093.90, "retorno": -0.0124, "cdi": 0.0107},
}

def main():
    df_pos = carregar_posicoes().query("cliente == 'antonia_rana'")
    df_flx = carregar_fluxos().query("cliente == 'antonia_rana'")

    df_calc = calcular_retorno_portfolio(df_pos, df_flx)

    print("=" * 105)
    print(f"{'Mês':<8} {'Patrim. Calc':>14} {'Patrim. Real':>14} {'Retorno Calc':>14} {'Retorno Real':>14} {'CDI BCB':>10} {'CDI Real':>10} {'Lucro Calc':>12}")
    print("=" * 105)

    erros_patrimonio = []
    erros_retorno = []

    for mes, gabarito in GABARITO.items():
        row = df_calc[df_calc["mes_referencia"] == mes]
        if row.empty:
            print(f"{mes:<8} {'SEM DADOS':>14}")
            continue

        r = row.iloc[0]
        patrimonio_calc = r["patrimonio"]
        retorno_calc    = r["retorno_md"] if r["retorno_md"] is not None else float("nan")
        cdi_bcb         = r["cdi_mensal"] if r["cdi_mensal"] is not None else float("nan")
        lucro_calc      = r["lucro"]

        diff_patrim = patrimonio_calc - gabarito["patrimonio"]
        diff_retorno = (retorno_calc - gabarito["retorno"]) * 100  # em pp

        erros_patrimonio.append(abs(diff_patrim))
        erros_retorno.append(abs(diff_retorno))

        flag = ""
        if abs(diff_retorno) > 0.10:   # diferença > 10bp
            flag = " <<<"

        print(
            f"{mes:<8} "
            f"{patrimonio_calc:>14,.2f} "
            f"{gabarito['patrimonio']:>14,.2f} "
            f"{retorno_calc:>13.2%} "
            f"{gabarito['retorno']:>13.2%} "
            f"{cdi_bcb:>9.2%} "
            f"{gabarito['cdi']:>9.2%} "
            f"{lucro_calc:>12,.2f}"
            f"{flag}"
        )

    print("=" * 105)

    # Resumo
    print(f"\nErro medio patrimonio: R$ {sum(erros_patrimonio)/len(erros_patrimonio):,.2f}")
    print(f"Erro medio retorno:    {sum(erros_retorno)/len(erros_retorno):.4f} pp")

    # Retorno acumulado
    retornos_calc = df_calc["retorno_md"].dropna()
    retornos_real = pd.Series([v["retorno"] for v in GABARITO.values()])
    cdis_calc     = df_calc["cdi_mensal"].dropna()

    print(f"\nRetorno acumulado CALCULADO: {acumular(retornos_calc):.4%}")
    print(f"Retorno acumulado REAL:      {acumular(retornos_real):.4%}")
    print(f"CDI acumulado BCB:           {acumular(cdis_calc):.4%}")
    print(f"CDI acumulado REAL:          {acumular(pd.Series([v['cdi'] for v in GABARITO.values()])):.4%}")


if __name__ == "__main__":
    main()
