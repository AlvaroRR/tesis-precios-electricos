"""
Validación rodante (rolling origin) de los modelos de CMg diario.

En vez de un único corte entrenamiento/prueba, se evalúa en varios trimestres
sucesivos. En cada pliegue el modelo se entrena SOLO con días anteriores al
trimestre de prueba (ventana creciente desde --inicio) y se mide en ese
trimestre. Así se respeta el orden temporal (los datos no son IID) y se ve si
la ventaja de un modelo sobre la persistencia se mantiene en el tiempo o
depende de un período en particular (Bergmeir y Benítez, 2012; Hyndman y
Athanasopoulos, 2021, sec. 5.10).

Datos: datos/cmg_diario.parquet (CMg reales del Coordinador Eléctrico
Nacional, convertidos con convertir_cmg.py).

Uso (desde la carpeta modelo_cmg):
    py src/validacion_rodante.py --sin-redes                 # rápido, sin PyTorch
    py src/validacion_rodante.py                             # con LSTM, GRU y CNN
    py src/validacion_rodante.py --horizonte 7 --sin-redes

Salidas en resultados/rodante_h<h>/:
    metricas_por_pliegue.csv   métricas por barra, modelo y trimestre de prueba
    resumen_rodante.csv        U de Theil media, desviación y % de pliegues que gana
    u_theil_por_pliegue.png    U de Theil de cada modelo en cada trimestre
"""
import argparse
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Reutiliza exactamente el mismo dataset, modelos y métricas del entrenamiento principal
sys.path.insert(0, str(Path(__file__).resolve().parent))
from entrenar_cmg import (BARRAS_DEFECTO, COLORES, FUENTE, armar_dataset, columnas,  # noqa: E402
                          crear_modelos, elegir_barra, metricas)


def pliegues(primero: str, ultimo: str, meses: int) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Ventanas de prueba consecutivas de `meses` meses: [(desde, hasta), ...]."""
    bordes = pd.date_range(primero, ultimo, freq=f"{meses}MS")
    return [(a, b) for a, b in zip(bordes[:-1], bordes[1:])]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", default=Path("datos/cmg_diario.parquet"), type=Path)
    ap.add_argument("--barras", nargs="+", default=BARRAS_DEFECTO)
    ap.add_argument("--horizonte", type=int, default=1, help="días adelante")
    ap.add_argument("--inicio", default="2023-01-01", help="primer día de entrenamiento (régimen actual)")
    ap.add_argument("--primera-prueba", default="2025-01-01", help="inicio del primer trimestre de prueba")
    ap.add_argument("--fin", default="2026-12-01", help="fin del último pliegue (exclusivo)")
    ap.add_argument("--meses", type=int, default=3, help="largo de cada pliegue de prueba")
    ap.add_argument("--ventana", type=int, default=0,
                    help="días de entrenamiento (0 = ventana creciente desde --inicio)")
    ap.add_argument("--sin-redes", action="store_true", help="no entrenar LSTM/GRU/CNN")
    ap.add_argument("--salida", default=Path("resultados"), type=Path)
    args = ap.parse_args()

    con_redes = not args.sin_redes
    if con_redes:
        try:
            import torch  # noqa: F401
        except ImportError:
            raise SystemExit("Falta PyTorch: py -m pip install torch  (o usa --sin-redes)")

    datos = pd.read_parquet(args.datos)
    h, inicio = args.horizonte, pd.Timestamp(args.inicio)
    carpeta = args.salida / f"rodante_h{h}"
    carpeta.mkdir(parents=True, exist_ok=True)
    dias = datos.groupby("barra")["fecha"].count()
    barras = [elegir_barra(dias, b) for b in args.barras]
    folds = pliegues(args.primera_prueba, args.fin, args.meses)
    orden = ["Persistencia", "Estacional", "Ridge", "MLP"] + (["LSTM", "GRU", "CNN"] if con_redes else [])

    filas = []
    for barra in barras:
        serie = datos[datos["barra"] == barra].set_index("fecha")["cmg"].sort_index()
        df = armar_dataset(serie, h, None)
        x_tab, x_sec = columnas(df)
        for desde, hasta in folds:
            ini_ent = inicio if args.ventana <= 0 else max(inicio, desde - pd.Timedelta(days=args.ventana))
            ent = df[(df["fecha_obj"] >= ini_ent) & (df["fecha_obj"] < desde)]
            pru = df[(df["fecha_obj"] >= desde) & (df["fecha_obj"] < hasta)]
            if len(ent) < 200 or len(pru) < 20:
                print(f"{barra} {desde:%Y-%m}: muy pocos datos, se salta")
                continue
            t0 = time.time()
            res = {"Persistencia": pru["rezago_0"].to_numpy(), "Estacional": pru["anio_anterior"].to_numpy()}
            for nombre, (modelo, tipo) in crear_modelos(con_redes).items():
                cols = x_tab if tipo == "tabular" else x_sec
                modelo.fit(ent[cols], ent["objetivo"])
                res[nombre] = modelo.predict(pru[cols])
            y = pru["objetivo"].to_numpy()
            for nombre, p in res.items():
                filas.append({"barra": barra, "pliegue": f"{desde:%Y-%m}", "modelo": nombre,
                              "n_entreno": len(ent), "n_prueba": len(pru),
                              **metricas(y, p, res["Persistencia"])})
            print(f"{barra} prueba {desde:%Y-%m}→{hasta - pd.Timedelta(days=1):%Y-%m}: "
                  f"{len(ent)} días de entrenamiento, {len(pru)} de prueba ({time.time() - t0:.1f} s)")

    met = pd.DataFrame(filas)
    met.to_csv(carpeta / "metricas_por_pliegue.csv", index=False, float_format="%.4f")

    # Resumen: U de Theil media (y su dispersión) y % de pliegues×barras en que gana a la persistencia
    g = met.groupby("modelo")
    resumen = pd.DataFrame({
        "U_media": g["U_Theil"].mean(),
        "U_desv": g["U_Theil"].std(),
        "U_mediana": g["U_Theil"].median(),
        "gana_%": g["U_Theil"].apply(lambda u: (u < 1).mean() * 100),
        "MAE": g["MAE"].mean(),
        "R2": g["R2"].mean(),
    }).loc[[m for m in orden if m in g.groups]]
    resumen.to_csv(carpeta / "resumen_rodante.csv", float_format="%.3f")

    # U de Theil promedio de las barras, por pliegue
    por_pliegue = met.groupby(["pliegue", "modelo"])["U_Theil"].mean().unstack()[resumen.index]
    por_pliegue.to_csv(carpeta / "u_theil_por_pliegue.csv", float_format="%.3f")
    fig, eje = plt.subplots(figsize=(9, 4.2))
    for m in [m for m in resumen.index if m not in ("Persistencia", "Estacional", "MLP")]:
        eje.plot(por_pliegue.index, por_pliegue[m], marker="o", lw=2, color=COLORES[m], label=m)
    eje.axhline(1, color=COLORES["Persistencia"], ls="--", lw=1.2, label="Persistencia (U = 1)")
    eje.set_ylabel("U de Theil (promedio de barras)")
    eje.set_xlabel("Trimestre de prueba (inicio)")
    eje.set_title(f"Validación rodante, horizonte {h} día(s)")
    eje.spines[["top", "right"]].set_visible(False)
    eje.grid(axis="y", alpha=.3)
    eje.legend(frameon=False, ncol=3, fontsize=9)
    fig.text(0.01, 0.01, FUENTE, fontsize=7, color="#666")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(carpeta / "u_theil_por_pliegue.png", dpi=160)

    print(f"\n{len(folds)} pliegues de {args.meses} meses, {len(barras)} barras, horizonte {h} día(s)")
    print("\nResumen (U < 1 = mejor que persistencia):")
    print(resumen.round(3).to_string())
    print("\nU de Theil por pliegue (promedio de barras):")
    print(por_pliegue.round(3).to_string())
    print(f"\nArchivos en {carpeta}/")


if __name__ == "__main__":
    main()
