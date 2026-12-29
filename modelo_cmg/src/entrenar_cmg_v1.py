"""
Paso 2 (CMg): entrena con 3 años y valida con los 3 años siguientes modelos que
pronostican el costo marginal (CMg) diario de barras del SEN.

Datos: datos/cmg_diario.parquet (de convertir_cmg.py; fuente CEN, CMg reales)
y, opcional, ../modelo_indices/datos/series_mensuales.csv (índices de
combustibles de la CNE, ver modelo_indices/README.md).

Para cada barra se pronostica el CMg h días adelante, y_{t+h}, con:
    - rezagos del propio CMg: y_t, y_{t-1}, ..., y_{t-6}; promedios de 7 y 30 días
    - el mismo día del año anterior (y_{t+h-364}): captura estacionalidad hidrológica
    - día de la semana y mes (codificados con seno/coseno)
    - índices de combustibles del MES ANTERIOR (Brent, carbón, Henry Hub),
      para no usar información que todavía no se conocía (sin fuga de datos)

Modelos:
    1. Persistencia:            ŷ_{t+h} = y_t
    2. Estacional (año anterior): ŷ_{t+h} = y_{t+h-364}
    3. Ridge (lineal regularizado)
    4. Red neuronal MLP (16, 8)

Validación: entrenamiento = [inicio, corte), prueba = [corte, fin). Por defecto
2020-2022 y 2023-2025 (3 + 3 años).

Métricas (el CMg puede ser ~0 en horas solares, por eso no se usa MAPE puro):
    MAE  = (1/n) Σ |y - ŷ|                       [US$/MWh]
    RMSE = sqrt( (1/n) Σ (y - ŷ)² )              [US$/MWh]
    sMAPE = (100/n) Σ |y - ŷ| / ((|y| + |ŷ|)/2)  [%]

Uso (desde TESIS\\modelo_cmg):
    py src/entrenar_cmg.py --listar QUILLOTA          # buscar nombres de barras
    py src/entrenar_cmg.py                            # 4 barras por defecto, h = 1 día
    py src/entrenar_cmg.py --horizonte 30 --barras QUILLOTA______220 CRUCERO_______220
"""

import argparse
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# Barras representativas norte / centro / centro-sur / sur (se buscan por prefijo)
BARRAS_DEFECTO = ["CRUCERO", "QUILLOTA", "A.JAHUEL", "CHARRUA"]
INDICES = ["brent", "carbon", "henry_hub"]
SEMILLA = 42
warnings.filterwarnings("ignore", category=UserWarning)  # avisos de convergencia de la MLP
warnings.filterwarnings("ignore", message=".*ITERATIONS REACHED LIMIT.*")
COLORES = {"Real": "#1f2a30", "Persistencia": "#8a949b", "Estacional": "#00b894",
           "Ridge": "#257de0", "Red neuronal MLP": "#f47230"}


def elegir_barra(dias: pd.Series, pedido: str) -> str:
    """Acepta nombre exacto o prefijo. Con prefijo prefiere las de 220 kV y, entre
    ellas, la que tiene más días con dato en el período (el CEN cambió nombres)."""
    if pedido in dias.index:
        return pedido
    cands = [b for b in dias.index if b.upper().startswith(pedido.upper())]
    if not cands:
        raise SystemExit(f"No hay barra que empiece con '{pedido}'. Usa --listar {pedido}.")
    de_220 = [b for b in cands if b.endswith("220")] or cands
    return max(de_220, key=lambda b: dias[b])


def armar_dataset(serie: pd.Series, horizonte: int, indices: pd.DataFrame | None,
                  limpiar: bool = True) -> pd.DataFrame:
    """Tabla de entrenamiento para una barra (serie diaria indexada por fecha)."""
    s = serie.asfreq("D")  # días faltantes quedan como NaN y se descartan al final
    df = pd.DataFrame({"y": s})
    for k in range(7):
        df[f"rezago_{k}"] = s.shift(k)
    df["media_7"] = s.rolling(7).mean()
    df["media_30"] = s.rolling(30).mean()
    df["anio_anterior"] = s.shift(364 - horizonte)        # = y_{t+h-364}
    fecha_obj = df.index + pd.Timedelta(days=horizonte)
    df["fecha_obj"] = fecha_obj
    df["dow_sin"] = np.sin(2 * np.pi * fecha_obj.day_of_week / 7)
    df["dow_cos"] = np.cos(2 * np.pi * fecha_obj.day_of_week / 7)
    df["mes_sin"] = np.sin(2 * np.pi * fecha_obj.month / 12)
    df["mes_cos"] = np.cos(2 * np.pi * fecha_obj.month / 12)
    if indices is not None:
        # Valor del índice del mes anterior a la fecha t (ya publicado en t)
        mes_ant = (df.index.to_period("M") - 1).to_timestamp()
        for c in INDICES:
            df[c] = indices[c].reindex(mes_ant).to_numpy()
    df["objetivo"] = s.shift(-horizonte)
    return df.dropna() if limpiar else df


def metricas(y, p):
    return {"MAE": float(np.mean(np.abs(y - p))),
            "RMSE": float(np.sqrt(np.mean((y - p) ** 2))),
            "sMAPE_%": float(np.mean(np.abs(y - p) / ((np.abs(y) + np.abs(p)) / 2 + 1e-9)) * 100)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", default=Path("datos/cmg_diario.parquet"), type=Path)
    ap.add_argument("--indices", default=Path("../modelo_indices/datos/series_mensuales.csv"), type=Path)
    ap.add_argument("--barras", nargs="+", default=BARRAS_DEFECTO)
    ap.add_argument("--horizonte", type=int, default=1, help="días adelante")
    ap.add_argument("--inicio", default="2020-01-01")
    ap.add_argument("--corte", default="2023-01-01")
    ap.add_argument("--fin", default="2026-01-01")
    ap.add_argument("--listar", help="muestra las barras cuyo nombre contiene este texto y termina")
    ap.add_argument("--salida", default=Path("resultados"), type=Path)
    args = ap.parse_args()

    datos = pd.read_parquet(args.datos)
    if args.listar:
        sel = datos[datos["barra"].str.upper().str.contains(args.listar.upper(), regex=False)]
        resumen = sel.groupby("barra")["fecha"].agg(desde="min", hasta="max", dias="count")
        print(resumen.to_string())
        return

    indices = None
    if args.indices.exists():
        indices = pd.read_csv(args.indices, index_col="fecha", parse_dates=True)[INDICES]
    else:
        print(f"(sin índices de combustibles: no encontré {args.indices})")

    inicio, corte, fin = map(pd.Timestamp, (args.inicio, args.corte, args.fin))
    h = args.horizonte
    args.salida.mkdir(parents=True, exist_ok=True)

    filas, preds = [], []
    en_periodo = datos[(datos["fecha"] >= inicio) & (datos["fecha"] < fin)]
    dias = en_periodo.groupby("barra")["fecha"].count()
    barras = [elegir_barra(dias, b) for b in args.barras]
    for barra in barras:
        serie = datos[datos["barra"] == barra].set_index("fecha")["cmg"].sort_index()
        df = armar_dataset(serie, h, indices)
        df = df[(df["fecha_obj"] >= inicio) & (df["fecha_obj"] < fin)]
        ent, pru = df[df["fecha_obj"] < corte], df[df["fecha_obj"] >= corte]
        x_cols = [c for c in df.columns if c not in ("y", "objetivo", "fecha_obj")]
        print(f"{barra}: {len(ent)} días de entrenamiento, {len(pru)} de prueba")
        if len(ent) < 200 or len(pru) < 30:
            print("   -> muy pocos datos, se salta. Datos vacíos por columna (diagnóstico):")
            crudo = armar_dataset(serie, h, indices, limpiar=False)
            print(f"      serie: {serie.index.min()} a {serie.index.max()}, tipo índice {serie.index.dtype}")
            print("      " + crudo.isna().sum().to_string().replace("\n", "\n      "))
            continue

        resultado = {"Persistencia": pru["rezago_0"].to_numpy(),
                     "Estacional": pru["anio_anterior"].to_numpy()}
        modelos = {
            "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=10.0)),
            "Red neuronal MLP": make_pipeline(StandardScaler(), MLPRegressor(
                hidden_layer_sizes=(16, 8), alpha=3.0, solver="lbfgs", max_iter=5000,
                random_state=SEMILLA)),
        }
        for nombre, m in modelos.items():
            m.fit(ent[x_cols], ent["objetivo"])
            resultado[nombre] = m.predict(pru[x_cols])

        y = pru["objetivo"].to_numpy()
        for nombre, p in resultado.items():
            filas.append({"barra": barra, "modelo": nombre, "horizonte_dias": h,
                          "n_entreno": len(ent), "n_prueba": len(pru), **metricas(y, p)})
        preds.append(pd.DataFrame({"fecha": pru["fecha_obj"].to_numpy(), "barra": barra,
                                   "Real": y, **resultado}))

    if not filas:
        raise SystemExit("Ninguna barra tuvo datos suficientes: pégame el diagnóstico de arriba.")
    met = pd.DataFrame(filas)
    pred = pd.concat(preds, ignore_index=True)
    met.to_csv(args.salida / f"metricas_cmg_h{h}.csv", index=False, float_format="%.3f")
    pred.to_csv(args.salida / f"predicciones_cmg_h{h}.csv", index=False, float_format="%.3f")

    # Gráfico: promedio móvil de 30 días para que se lea (los datos diarios son muy ruidosos)
    fig, ejes = plt.subplots(len(barras), 1, figsize=(12, 2.8 * len(barras)), sharex=True, squeeze=False)
    for eje, barra in zip(ejes[:, 0], barras):
        d = pred[pred["barra"] == barra].set_index("fecha")
        for col in ["Real", "Persistencia", "Estacional", "Ridge", "Red neuronal MLP"]:
            eje.plot(d.index, d[col].rolling(30).mean(), color=COLORES[col],
                     lw=2 if col == "Real" else 1.4, ls="--" if col == "Persistencia" else "-", label=col)
        eje.set_title(f"{barra}  [US$/MWh, media móvil 30 días]", loc="left", fontsize=10)
        eje.grid(color="#e7e7e7", lw=0.6)
        for lado in ("top", "right"):
            eje.spines[lado].set_visible(False)
    m, e = ejes[0, 0].get_legend_handles_labels()
    fig.legend(m, e, loc="upper center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 0.985))
    fig.suptitle(f"CMg diario, pronóstico a {h} día(s): entrenamiento {inicio:%Y}–{corte.year - 1}, "
                 f"prueba {corte:%Y}–{fin.year - 1}", y=0.999, fontsize=11)
    fig.text(0.01, 0.003, "Fuente: Coordinador Eléctrico Nacional (CMg reales) y CNE (índices). "
             "Elaboración propia.", fontsize=8, color="#5f6b73")
    fig.tight_layout(rect=(0, 0.01, 1, 0.95))
    fig.savefig(args.salida / f"pronostico_cmg_h{h}.png", dpi=150)

    print(f"\nPeríodo de prueba {corte:%Y-%m-%d} a {fin:%Y-%m-%d}, horizonte {h} día(s)\n")
    for metrica in ("MAE", "sMAPE_%"):
        tabla = met.pivot(index="barra", columns="modelo", values=metrica)
        tabla = tabla[["Persistencia", "Estacional", "Ridge", "Red neuronal MLP"]]
        tabla["mejor"] = tabla.idxmin(axis=1)
        print(f"{metrica}:\n{tabla.round(2).to_string()}\n")
    print(f"Archivos en {args.salida}/")


if __name__ == "__main__":
    main()
