"""
Paso 3: caracterización de clientes libres y regulados a partir de la demanda real estimada.

Entrada: datos/procesado/demanda_real_estimada_por_retiro.parquet (salida de unir_demanda.py).
Cada fila es la energía horaria [kWh] de un RETIRO (punto de consumo) en una BARRA,
abastecido por un SUMINISTRADOR, con un TIPO de retiro.

Qué calcula (por tipo y por retiro):
  * energía total del periodo [MWh] (demanda en positivo: demanda_kwh = -medida_kwh)
  * demanda horaria promedio y máxima [MW]  (1 kWh en una hora = 1 kW medio)
  * factor de carga = promedio / máximo
  * número de barras y suministradores
Y el promedio por retiro de cada tipo (p. ej., "un cliente libre promedio").

Los valores de `tipo` no están documentados por el CEN; se dedujeron de los datos (ver TIPOS_LIBRE).

Fuente: Coordinador Eléctrico Nacional, API SIP, recurso demanda-real-estimada/v4/findByDate
(https://portal.api.coordinador.cl/documentacion).

Uso:  python src/clientes_libres.py
"""
from pathlib import Path

import pandas as pd

PROC = Path(__file__).resolve().parent.parent / "datos" / "procesado"
# Valores de `tipo` observados en junio 2025 (prueba del 06-11-2026):
#   L   = cliente libre (201 retiros; grandes consumidores, p. ej. mineras)
#   L_D = cliente libre conectado en distribución (3.199 retiros)
#   R   = retiro regulado (91 retiros; son las distribuidoras, no clientes individuales)
TIPOS_LIBRE = {"L", "L_D"}


def main():
    df = pd.read_parquet(PROC / "demanda_real_estimada_por_retiro.parquet")
    df["tipo"] = df["tipo"].astype(str).str.strip()

    print("Valores de `tipo` encontrados (filas):")
    print(df["tipo"].value_counts().to_string())
    print(f"Filas con demanda negativa (inyección neta, revisar): {(df['demanda_kwh'] < 0).sum():,}\n")

    # Demanda horaria de cada retiro: se suma sobre sus barras (si tiene más de una)
    horaria = df.groupby(["tipo", "retiro", "fecha_hora"], as_index=False)["demanda_kwh"].sum()

    por_retiro = horaria.groupby(["tipo", "retiro"]).agg(
        energia_MWh=("demanda_kwh", lambda s: s.sum() / 1000),
        demanda_media_MW=("demanda_kwh", lambda s: s.mean() / 1000),  # kWh en 1 h = kW medio
        demanda_max_MW=("demanda_kwh", lambda s: s.max() / 1000),
        horas=("fecha_hora", "nunique"),
    ).reset_index()
    barras = df.groupby(["tipo", "retiro"])["barra"].agg(
        n_barras="nunique", barras=lambda s: "; ".join(sorted(s.astype(str).unique()))).reset_index()
    por_retiro = por_retiro.merge(barras, on=["tipo", "retiro"])
    por_retiro["factor_carga"] = por_retiro["demanda_media_MW"] / por_retiro["demanda_max_MW"]
    por_retiro["es_libre"] = por_retiro["tipo"].str.upper().isin(TIPOS_LIBRE)

    # Promedio por retiro según tipo ("el cliente libre promedio")
    resumen_tipo = por_retiro.groupby("tipo").agg(
        n_retiros=("retiro", "nunique"),
        energia_total_GWh=("energia_MWh", lambda s: s.sum() / 1000),
        energia_prom_por_retiro_MWh=("energia_MWh", "mean"),
        energia_mediana_por_retiro_MWh=("energia_MWh", "median"),
        demanda_media_prom_MW=("demanda_media_MW", "mean"),
        factor_carga_prom=("factor_carga", "mean"),
    ).round(3)

    # Fila extra: todos los clientes libres juntos (L + L_D)
    libres = por_retiro[por_retiro["es_libre"]]
    resumen_tipo.loc["LIBRES (L + L_D)"] = [
        libres["retiro"].nunique(), libres["energia_MWh"].sum() / 1000, libres["energia_MWh"].mean(),
        libres["energia_MWh"].median(), libres["demanda_media_MW"].mean(), libres["factor_carga"].mean()]
    resumen_tipo = resumen_tipo.round(3)

    por_retiro.to_csv(PROC / "retiros_resumen.csv", index=False, encoding="utf-8-sig")
    por_retiro[por_retiro["es_libre"]].to_csv(PROC / "clientes_libres.csv", index=False, encoding="utf-8-sig")
    resumen_tipo.to_csv(PROC / "resumen_por_tipo.csv", encoding="utf-8-sig")

    print("Resumen por tipo de retiro:")
    print(resumen_tipo.to_string())
    print(f"\nArchivos en {PROC}: retiros_resumen.csv, clientes_libres.csv, resumen_por_tipo.csv")


if __name__ == "__main__":
    main()
