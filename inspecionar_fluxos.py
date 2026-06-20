import sys
sys.path.insert(0, ".")
from src.dados import carregar_posicoes, carregar_fluxos

df_pos = carregar_posicoes()
df_flx = carregar_fluxos()

flx = df_flx.groupby("mes_referencia")["valor"].agg(["count", "sum"]).reset_index()
flx.columns = ["mes", "n_fluxos", "cf_liquido"]
print("Fluxos por mes:")
print(flx.to_string(index=False))
