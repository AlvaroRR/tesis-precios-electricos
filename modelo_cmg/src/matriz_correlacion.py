"""
Matriz de correlación y autocorrelación del CMg: sirve para JUSTIFICAR dos
supuestos de la metodología.

1. Supuesto de demanda: ¿la demanda explica parte del CMg? Se calcula la
   correlación entre el CMg diario de las barras, la demanda regulada diaria del
   SEN y los índices de combustibles. Se usan dos coeficientes:
       Pearson   r   = cov(x, y) / (σ_x σ_y)          (relación lineal)
       Spearman  ρ   = Pearson aplicado a los rangos   (relación monótona, robusta a peaks)

2. Datos no IID: la función de autocorrelación (ACF) del CMg,
       ρ(k) = corr(y_t, y_{t-k}),
   muestra que el CMg de hoy depende de los días anteriores. Si los datos fueran
   IID (independientes e idénticamente distribuidos), ρ(k) quedaría dentro de la
   banda ±1,96/√n. Por eso la validación se hace separando por fecha.

Fuentes:
  - CMg: Coordinador Eléctrico Nacional, Costos Marginales Reales
         (datos/cmg_diario.parquet, de convertir_cmg.py).
  - Demanda: Coordinador Eléctrico Nacional, descargable «Retiros físicos y
         valorizados» (portal web, filtro cliente regulado): TSV diarios por barra.
  - Índices: CNE, anexos ITP PNP enero 2027 (../modelo_indices/datos/series_mensuales.csv).

Uso (desde TESIS\\modelo_cmg):
    py src/matriz_correlacion.py --demanda "F:\\Descargas\\Demanda Chile"
    py src/matriz_correlacion.py --inicio 2018-01-01      # todo el período, para comparar
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from entrenar_cmg import BARRAS_DEFECTO, INDICES, elegir_barra

FUENTE = ("Fuente: Coordinador Eléctrico Nacional (CMg reales; retiros físicos, clientes regulados) "
          "y CNE (índices de combustibles). Elaboración propia.")


def leer_demanda(carpeta: Path) -> pd.Series:
    """Suma la energía retirada por todas las barras para cada día (MWh/día)."""
    archivos = sorted(carpeta.glob("*.tsv")) + sorted(carpeta.glob("*.txt")) + sorted(carpeta.glob("*.csv"))
    if not archivos:
        raise SystemExit(f"No encontré archivos .tsv/.csv en {carpeta}")
    partes = []
    for a in archivos:
        df = pd.read_csv(a, sep="\t", encoding="utf-8-sig", decimal=",",
                         usecols=["fecha", "retiro_ajustado_sum"])
        partes.append(df)
        print(f"  demanda: {a.name} ({len(df):,} filas)")
    df = pd.concat(partes, ignore_index=True)
    df["fecha"] = pd.to_datetime(df["fecha"], dayfirst=True, format="mixed")
    df["retiro_ajustado_sum"] = pd.to_numeric(df["retiro_ajustado_sum"], errors="coerce").abs()
    # OJO unidad: si el retiro viene en kWh, el total queda en kWh/día; la
    # correlación no cambia con la unidad.
    total = df.groupby("fecha")["retiro_ajustado_sum"].sum().rename("demanda_regulada")
    # Días con descarga incompleta (total muy bajo) se dejan fuera
    incompletos = total < 0.5 * total.median()
    if incompletos.any():
        print(f"  demanda: {incompletos.sum()} días incompletos descartados")
    return total[~incompletos]


def mapa_calor(matriz: pd.DataFrame, titulo: str, salida: Path):
    fig, eje = plt.subplots(figsize=(0.75 * len(matriz) + 3, 0.6 * len(matriz) + 1.6))
    imagen = eje.imshow(matriz.values, cmap="RdBu_r", vmin=-1, vmax=1)
    eje.set_xticks(range(len(matriz)), matriz.columns, rotation=45, ha="right")
    eje.set_yticks(range(len(matriz)), matriz.index)
    for i in range(len(matriz)):
        for j in range(len(matriz)):
            v = matriz.values[i, j]
            eje.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8,
                     color="white" if abs(v) > 0.6 else "#1f2a30")
    fig.colorbar(imagen, ax=eje, shrink=0.8)
    eje.set_title(titulo, fontsize=10, loc="left")
    fig.text(0.01, 0.005, FUENTE, fontsize=6, color="#5f6b73")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(salida, dpi=150)
    plt.close(fig)


def graficar_acf(tabla: pd.DataFrame, columnas: list, rezagos: int, salida: Path):
    """Autocorrelación del CMg de cada barra, con la banda de 95 % de datos IID."""
    fig, eje = plt.subplots(figsize=(9, 4))
    k = np.arange(1, rezagos + 1)
    for c in columnas:
        s = tabla[c].dropna()
        eje.plot(k, [s.autocorr(lag=int(i)) for i in k], marker="o", ms=3, lw=1.2, label=c)
    n = tabla[columnas].dropna().shape[0]
    banda = 1.96 / np.sqrt(n)
    eje.axhspan(-banda, banda, color="#c2c2c2", alpha=0.5, label="Banda 95 % si fuera IID")
    eje.axhline(0, color="#5f6b73", lw=0.8)
    eje.set_xlabel("Rezago k [días]")
    eje.set_ylabel("ρ(k)")
    eje.set_title("Autocorrelación del CMg diario: los días NO son independientes (no IID)",
                  fontsize=10, loc="left")
    eje.grid(color="#e7e7e7", lw=0.6)
    for lado in ("top", "right"):
        eje.spines[lado].set_visible(False)
    eje.legend(frameon=False, fontsize=8, ncol=3)
    fig.text(0.01, 0.005, FUENTE, fontsize=6, color="#5f6b73")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(salida, dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", default=Path("datos/cmg_diario.parquet"), type=Path)
    ap.add_argument("--demanda", type=Path, help="carpeta con los TSV de retiros (opcional)")
    ap.add_argument("--indices", default=Path("../modelo_indices/datos/series_mensuales.csv"), type=Path)
    ap.add_argument("--barras", nargs="+", default=BARRAS_DEFECTO)
    ap.add_argument("--inicio", default="2023-01-01")
    ap.add_argument("--fin", default="2025-05-01", help="la demanda descargada llega a abr-2025")
    ap.add_argument("--salida", default=Path("resultados/correlacion"), type=Path)
    args = ap.parse_args()
    args.salida.mkdir(parents=True, exist_ok=True)
    inicio, fin = pd.Timestamp(args.inicio), pd.Timestamp(args.fin)

    # CMg diario de las barras elegidas, una columna por barra
    datos = pd.read_parquet(args.datos)
    datos = datos[(datos["fecha"] >= inicio) & (datos["fecha"] < fin)]
    dias = datos.groupby("barra")["fecha"].count()
    barras = [elegir_barra(dias, b) for b in args.barras]
    tabla = datos[datos["barra"].isin(barras)].pivot_table(index="fecha", columns="barra", values="cmg")
    tabla.columns = ["CMg " + c.split("_")[0] for c in tabla.columns]
    cols_cmg = list(tabla.columns)

    if args.demanda:
        tabla = tabla.join(leer_demanda(args.demanda), how="left")
    if args.indices.exists():
        ind = pd.read_csv(args.indices, index_col="fecha", parse_dates=True)[INDICES]
        # Índice mensual repetido en cada día del mes
        tabla = tabla.join(ind.reindex(tabla.index, method="ffill"))

    tabla.to_csv(args.salida / "tabla_diaria.csv", float_format="%.3f")
    periodo = f"{inicio:%m-%Y} a {(fin - pd.Timedelta(days=1)):%m-%Y}"
    for metodo in ("pearson", "spearman"):
        matriz = tabla.corr(method=metodo)
        matriz.to_csv(args.salida / f"matriz_{metodo}.csv", float_format="%.3f")
        mapa_calor(matriz, f"Correlación de {metodo.capitalize()}, datos diarios {periodo}",
                   args.salida / f"matriz_{metodo}.png")
        print(f"\nMatriz de correlación de {metodo.capitalize()} ({periodo}):")
        print(matriz.round(2).to_string())

    graficar_acf(tabla, cols_cmg, 60, args.salida / "autocorrelacion_cmg.png")
    print("\nAutocorrelación del CMg (rezagos 1, 7 y 30 días):")
    for c in cols_cmg:
        s = tabla[c].dropna()
        print(f"  {c:<14} ρ(1)={s.autocorr(1):.2f}  ρ(7)={s.autocorr(7):.2f}  ρ(30)={s.autocorr(30):.2f}")
    print(f"  banda IID 95 %: ±{1.96 / np.sqrt(tabla[cols_cmg].dropna().shape[0]):.2f}")
    print(f"\nArchivos en {args.salida}/")


if __name__ == "__main__":
    main()
