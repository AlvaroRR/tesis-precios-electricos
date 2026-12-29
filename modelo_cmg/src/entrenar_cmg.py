"""
Paso 2 (CMg), versión 2: compara modelos que pronostican el costo marginal (CMg)
diario de barras del SEN, entrenando SOLO después del cambio de régimen.

Cambios respecto de la v1 (pedidos por el profesor guía, dic-2026):
  - Se agregan redes profundas: LSTM, GRU y CNN 1D (ver redes.py, PyTorch).
    La MLP sigue siendo la "red neuronal de 2 capas" (16 y 8 neuronas).
  - Entrenamiento acotado al período posterior al cambio de régimen
    (más solar en el sistema): entrena 2023-2024 y valida desde 2025.
  - Métricas: MAE, RMSE, sMAPE, R² y U de Theil (error relativo a la
    persistencia), y una matriz modelos × métricas.
  - Gráficos: una figura por barra con un panel por modelo, y un mapa de calor
    de la U de Theil (barra × modelo).

Por qué la validación es por fecha y no al azar: una serie de tiempo NO es IID
(cada día depende de los anteriores, ver matriz_correlacion.py, gráfico de
autocorrelación). Si se mezclaran días al azar entre entrenamiento y prueba, el
modelo "vería" días vecinos a los de la prueba y el error saldría optimista.

Datos: datos/cmg_diario.parquet (de convertir_cmg.py; fuente: Coordinador
Eléctrico Nacional, Costos Marginales Reales) y ../modelo_indices/datos/
series_mensuales.csv (índices de combustibles, CNE; ver modelo_indices/README.md).

Para cada barra se pronostica el CMg h días adelante, y_{t+h}, con:
    - los últimos 14 días de CMg: y_{t-13}, ..., y_t (las redes LSTM/GRU/CNN los
      leen como secuencia; Ridge y la MLP usan los 7 últimos y promedios de 7 y 30 días)
    - el mismo día del año anterior (y_{t+h-364})
    - día de la semana y mes (codificados con seno/coseno)
    - opcional (--con-indices): índices de combustibles del MES ANTERIOR (Brent,
      carbón, Henry Hub). Por defecto NO se usan: con solo 2 años de entrenamiento
      hay 24 valores mensuales distintos, el modelo los usa como "etiqueta" del mes
      y en 2025-2026 quedan fuera del rango visto (prueba del 10-12-2026: con
      índices la MLP empeora de U = 1,9 a U = 4,2 y Ridge de 0,94 a 0,99).

Modelos:
    1. Persistencia (línea base):    ŷ_{t+h} = y_t
    2. Estacional (año anterior):    ŷ_{t+h} = y_{t+h-364}
    3. Ridge (lineal regularizado)
    4. MLP: red neuronal de 2 capas ocultas (16, 8)
    5. LSTM   6. GRU   7. CNN 1D     (redes.py)

Métricas (el CMg puede ser ~0 en horas solares, por eso no se usa MAPE puro):
    MAE   = (1/n) Σ |y - ŷ|                          [US$/MWh]
    RMSE  = sqrt( (1/n) Σ (y - ŷ)² )                 [US$/MWh]
    sMAPE = (100/n) Σ |y - ŷ| / ((|y| + |ŷ|)/2)      [%]
    R²    = 1 - Σ (y - ŷ)² / Σ (y - ȳ)²              (1 = perfecto, 0 = igual a la media)
    U     = RMSE(modelo) / RMSE(persistencia)        (U de Theil; < 1 le gana a la persistencia)

Uso (desde TESIS\\modelo_cmg):
    py src/entrenar_cmg.py                         # 4 barras, h = 1 día
    py src/entrenar_cmg.py --horizonte 7
    py src/entrenar_cmg.py --sin-redes             # solo Ridge/MLP (sin PyTorch)
    py src/entrenar_cmg.py --todas --sin-redes     # TODAS las barras con datos completos (~1 h)
    py src/entrenar_cmg.py --todas                 # todas, con LSTM/GRU/CNN (~8-10 h, reanudable)
    py src/entrenar_cmg.py --inicio 2020-01-01 --corte 2023-01-01 --fin 2026-01-01   # config. v1
"""

import argparse
import time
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
LARGO_SECUENCIA = 14   # días que leen la LSTM, la GRU y la CNN
SEMILLA = 42
warnings.filterwarnings("ignore", category=UserWarning)  # avisos de convergencia de la MLP
warnings.filterwarnings("ignore", message=".*ITERATIONS REACHED LIMIT.*")

COLOR_REAL = "#1f2a30"
COLORES = {"Persistencia": "#8a949b", "Estacional": "#00b894", "Ridge": "#257de0",
           "MLP": "#f47230", "LSTM": "#2f9e44", "GRU": "#9c36b5", "CNN": "#c2255c"}
FUENTE = ("Fuente: Coordinador Eléctrico Nacional (CMg reales) y CNE (índices de combustibles). "
          "Elaboración propia.")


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
    for k in range(LARGO_SECUENCIA):
        df[f"rezago_{k}"] = s.shift(k)          # rezago_0 = y_t (hoy)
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


def columnas(df: pd.DataFrame) -> tuple[list, list]:
    """Columnas de entrada: (tabulares para Ridge/MLP, secuencia+exógenas para redes)."""
    exogenas = ["anio_anterior", "dow_sin", "dow_cos", "mes_sin", "mes_cos"] + \
        [c for c in INDICES if c in df.columns]
    tabulares = [f"rezago_{k}" for k in range(7)] + ["media_7", "media_30"] + exogenas
    # Secuencia del día más antiguo (rezago_13) al más reciente (rezago_0)
    secuencia = [f"rezago_{k}" for k in reversed(range(LARGO_SECUENCIA))]
    return tabulares, secuencia + exogenas


def crear_modelos(con_redes: bool) -> dict:
    """Modelos entrenables: nombre -> (modelo, tipo de entrada)."""
    modelos = {
        "Ridge": (make_pipeline(StandardScaler(), Ridge(alpha=10.0)), "tabular"),
        # Red neuronal de 2 capas ocultas (16 y 8 neuronas), muy regularizada
        "MLP": (make_pipeline(StandardScaler(), MLPRegressor(
            hidden_layer_sizes=(16, 8), alpha=3.0, solver="lbfgs", max_iter=5000,
            random_state=SEMILLA)), "tabular"),
    }
    if con_redes:
        from redes import PronosticadorProfundo
        for tipo in ("LSTM", "GRU", "CNN"):
            modelos[tipo] = (PronosticadorProfundo(tipo, LARGO_SECUENCIA), "secuencia")
    return modelos


def metricas(y, p, p_persistencia) -> dict:
    error = y - p
    rmse = float(np.sqrt(np.mean(error ** 2)))
    rmse_p = float(np.sqrt(np.mean((y - p_persistencia) ** 2)))
    return {"MAE": float(np.mean(np.abs(error))),
            "RMSE": rmse,
            "sMAPE_%": float(np.mean(np.abs(error) / ((np.abs(y) + np.abs(p)) / 2 + 1e-9)) * 100),
            "R2": float(1 - np.sum(error ** 2) / np.sum((y - y.mean()) ** 2)),
            "U_Theil": rmse / rmse_p}


# ---------------------------------------------------------------------------
# Gráficos
# ---------------------------------------------------------------------------
def _limpiar_eje(eje):
    eje.grid(color="#e7e7e7", lw=0.6)
    for lado in ("top", "right"):
        eje.spines[lado].set_visible(False)


def graficar_barra(barra, d: pd.DataFrame, met: pd.DataFrame, modelos: list, h, salida: Path):
    """Un panel por modelo: real vs. pronóstico (promedio semanal para que se lea),
    con MAE, R² y U de Theil en el título del panel."""
    semanal = d.set_index("fecha").resample("W").mean(numeric_only=True)
    fig, ejes = plt.subplots(len(modelos), 1, figsize=(9, 1.7 * len(modelos)),
                             sharex=True, sharey=True)
    for eje, modelo in zip(ejes, modelos):
        m = met[met["modelo"] == modelo].iloc[0]
        eje.plot(semanal.index, semanal["Real"], color=COLOR_REAL, lw=1.6, label="Real")
        eje.plot(semanal.index, semanal[modelo], color=COLORES[modelo], lw=1.4)
        eje.set_title(f"{modelo}   MAE {m['MAE']:.1f} US$/MWh   R² {m['R2']:.2f}   "
                      f"U de Theil {m['U_Theil']:.2f}", fontsize=9, loc="left", color=COLORES[modelo])
        _limpiar_eje(eje)
    ejes[0].legend(loc="upper right", frameon=False, fontsize=8)
    fig.suptitle(f"{barra}: CMg pronosticado a {h} día(s) vs. real [US$/MWh, promedio semanal]",
                 fontsize=10, x=0.01, ha="left")
    fig.text(0.01, 0.003, FUENTE, fontsize=7, color="#5f6b73")
    fig.tight_layout(rect=(0, 0.015, 1, 0.985))
    fig.savefig(salida, dpi=150)
    plt.close(fig)


def graficar_mapa(met: pd.DataFrame, modelos: list, h, salida: Path):
    """Mapa de calor de la U de Theil (barra × modelo): azul le gana a la persistencia."""
    tabla = met.pivot(index="barra", columns="modelo", values="U_Theil")
    tabla = tabla[[m for m in modelos if m != "Persistencia"]]
    fig, eje = plt.subplots(figsize=(1.2 * tabla.shape[1] + 3.5, 0.5 * tabla.shape[0] + 1.6))
    imagen = eje.imshow(tabla.values, cmap="RdBu_r", vmin=0.5, vmax=1.5, aspect="auto")
    eje.set_xticks(range(tabla.shape[1]), tabla.columns)
    eje.set_yticks(range(tabla.shape[0]), tabla.index)
    for i in range(tabla.shape[0]):
        for j in range(tabla.shape[1]):
            v = tabla.values[i, j]
            eje.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=9,
                     color="white" if abs(v - 1) > 0.3 else COLOR_REAL)
    fig.colorbar(imagen, ax=eje, label="U de Theil")
    eje.set_title(f"U de Theil (RMSE modelo / RMSE persistencia), h = {h} día(s). "
                  "Menor a 1: le gana a la persistencia", fontsize=9, loc="left")
    fig.text(0.01, 0.005, FUENTE, fontsize=6.5, color="#5f6b73")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(salida, dpi=150)
    plt.close(fig)


def graficar_distribucion_u(met: pd.DataFrame, modelos: list, h, salida: Path):
    """Con cientos de barras un mapa de calor no se lee: se muestra la distribución
    de la U de Theil de cada modelo (caja = 50 % central de las barras)."""
    mods = [m for m in modelos if m != "Persistencia" and m in set(met["modelo"])]
    datos_u = [met.loc[met["modelo"] == m, "U_Theil"].clip(upper=3).to_numpy() for m in mods]
    fig, eje = plt.subplots(figsize=(9, 4.5))
    caja = eje.boxplot(datos_u, patch_artist=True, showfliers=False, widths=0.55)
    eje.set_xticks(range(1, len(mods) + 1), mods)
    for parche, m in zip(caja["boxes"], mods):
        parche.set_facecolor(COLORES[m]); parche.set_alpha(0.55)
    for linea in caja["medians"]:
        linea.set_color(COLOR_REAL)
    eje.axhline(1, color=COLOR_REAL, lw=1, ls="--")
    eje.text(len(mods) + 0.45, 1, "persistencia", va="bottom", ha="right", fontsize=8, color="#5f6b73")
    n_barras = met["barra"].nunique()
    eje.set_ylabel("U de Theil (< 1 le gana a la persistencia)")
    eje.set_title(f"U de Theil en {n_barras} barras del SEN, h = {h} día(s)", loc="left", fontsize=10)
    _limpiar_eje(eje)
    fig.text(0.01, 0.005, FUENTE, fontsize=7, color="#5f6b73")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(salida, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", default=Path("datos/cmg_diario.parquet"), type=Path)
    ap.add_argument("--indices", default=Path("../modelo_indices/datos/series_mensuales.csv"), type=Path)
    ap.add_argument("--barras", nargs="+", default=BARRAS_DEFECTO)
    ap.add_argument("--horizonte", type=int, default=1, help="días adelante")
    ap.add_argument("--inicio", default="2023-01-01", help="primer día de entrenamiento")
    ap.add_argument("--corte", default="2025-01-01", help="primer día de prueba")
    ap.add_argument("--fin", default="2027-01-01", help="día siguiente al último de prueba")
    ap.add_argument("--todas", action="store_true",
                    help="entrenar en TODAS las barras con datos casi completos (ignora --barras)")
    ap.add_argument("--cobertura", type=float, default=0.95,
                    help="con --todas: fracción mínima de días con dato en el período (0-1)")
    ap.add_argument("--con-indices", action="store_true",
                    help="agregar índices de combustibles CNE como variables")
    ap.add_argument("--sin-redes", action="store_true", help="no entrenar LSTM/GRU/CNN")
    ap.add_argument("--listar", help="muestra las barras cuyo nombre contiene este texto y termina")
    ap.add_argument("--salida", default=Path("resultados"), type=Path)
    args = ap.parse_args()

    datos = pd.read_parquet(args.datos)
    if args.listar:
        sel = datos[datos["barra"].str.upper().str.contains(args.listar.upper(), regex=False)]
        resumen = sel.groupby("barra")["fecha"].agg(desde="min", hasta="max", dias="count")
        print(resumen.to_string())
        return

    con_redes = not args.sin_redes
    if con_redes:
        try:
            import torch  # noqa: F401
        except ImportError:
            raise SystemExit("Falta PyTorch: py -m pip install torch  (o usa --sin-redes)")

    indices = None
    if args.con_indices and args.indices.exists():
        indices = pd.read_csv(args.indices, index_col="fecha", parse_dates=True)[INDICES]
        # El último mes publicado se repite hacia adelante (los índices llegan a 2026-08)
        meses = pd.date_range(indices.index.min(), "2027-01-01", freq="MS")
        indices = indices.reindex(meses).ffill()
    elif args.con_indices:
        print(f"(sin índices de combustibles: no encontré {args.indices})")

    inicio, corte, fin = map(pd.Timestamp, (args.inicio, args.corte, args.fin))
    h = args.horizonte
    carpeta = args.salida / (f"cmg_h{h}_todas" if args.todas else f"cmg_h{h}")
    carpeta.mkdir(parents=True, exist_ok=True)

    filas, preds = [], []
    en_periodo = datos[(datos["fecha"] >= inicio) & (datos["fecha"] < fin)]
    dias = en_periodo.groupby("barra")["fecha"].count()
    if args.todas:
        # Barras con dato en al menos --cobertura de los días del período
        dias_periodo = (min(fin, en_periodo["fecha"].max() + pd.Timedelta(days=1)) - inicio).days
        barras = sorted(dias[dias >= args.cobertura * dias_periodo].index)
        print(f"--todas: {len(barras)} de {len(dias)} barras tienen al menos "
              f"{args.cobertura:.0%} de los {dias_periodo} días con dato")
        # Reanudable: si ya hay métricas guardadas, se saltan esas barras
        archivo_avance = carpeta / "metricas.csv"
        if archivo_avance.exists():
            previas = pd.read_csv(archivo_avance)
            filas = previas.to_dict("records")
            hechas = set(previas["barra"])
            barras = [b for b in barras if b not in hechas]
            print(f"   reanudando: {len(hechas)} barras ya listas, faltan {len(barras)}")
    else:
        barras = [elegir_barra(dias, b) for b in args.barras]
    t_inicio = time.time()
    modelos_orden = ["Persistencia", "Estacional", "Ridge", "MLP"] + \
        (["LSTM", "GRU", "CNN"] if con_redes else [])

    for i_barra, barra in enumerate(barras, start=1):
        if args.todas:
            transcurrido = time.time() - t_inicio
            resta = transcurrido / max(i_barra - 1, 1) * (len(barras) - i_barra + 1) if i_barra > 1 else 0
            print(f"[{i_barra}/{len(barras)}] quedan ~{resta / 60:.0f} min", end="  ")
        serie = datos[datos["barra"] == barra].set_index("fecha")["cmg"].sort_index()
        df = armar_dataset(serie, h, indices)
        df = df[(df["fecha_obj"] >= inicio) & (df["fecha_obj"] < fin)]
        ent, pru = df[df["fecha_obj"] < corte], df[df["fecha_obj"] >= corte]
        print(f"{barra}: {len(ent)} días de entrenamiento "
              f"({ent['fecha_obj'].min():%Y-%m-%d} a {ent['fecha_obj'].max():%Y-%m-%d}), "
              f"{len(pru)} de prueba")
        if len(ent) < 200 or len(pru) < 30:
            if args.todas:
                print("   -> muy pocos datos, se salta")
                continue
            print("   -> muy pocos datos, se salta. Datos vacíos por columna (diagnóstico):")
            crudo = armar_dataset(serie, h, indices, limpiar=False)
            print("      " + crudo.isna().sum().to_string().replace("\n", "\n      "))
            continue

        x_tab, x_sec = columnas(df)
        resultado = {"Persistencia": pru["rezago_0"].to_numpy(),
                     "Estacional": pru["anio_anterior"].to_numpy()}
        for nombre, (modelo, tipo_entrada) in crear_modelos(con_redes).items():
            cols = x_tab if tipo_entrada == "tabular" else x_sec
            t0 = time.time()
            modelo.fit(ent[cols], ent["objetivo"])
            resultado[nombre] = modelo.predict(pru[cols])
            if not args.todas:
                print(f"   {nombre:<6} entrenado en {time.time() - t0:5.1f} s")

        y = pru["objetivo"].to_numpy()
        for nombre, p in resultado.items():
            filas.append({"barra": barra, "modelo": nombre, "horizonte_dias": h,
                          "n_entreno": len(ent), "n_prueba": len(pru),
                          **metricas(y, p, resultado["Persistencia"])})
        if args.todas:
            # Con todas las barras no se guardan predicciones (serían millones de filas);
            # las métricas se guardan después de cada barra para poder reanudar.
            pd.DataFrame(filas).to_csv(carpeta / "metricas.csv", index=False, float_format="%.4f")
        else:
            preds.append(pd.DataFrame({"fecha": pru["fecha_obj"].to_numpy(), "barra": barra,
                                       "Real": y, **resultado}))

    if not filas:
        raise SystemExit("Ninguna barra tuvo datos suficientes: pégame el diagnóstico de arriba.")
    met = pd.DataFrame(filas)
    met.to_csv(carpeta / "metricas.csv", index=False, float_format="%.4f")
    if preds:
        pred = pd.concat(preds, ignore_index=True)
        pred.to_csv(carpeta / "predicciones.csv", index=False, float_format="%.3f")

    # Matriz modelos × métricas (promedio de las barras), lista para el informe
    matriz = met.groupby("modelo")[["MAE", "RMSE", "sMAPE_%", "R2", "U_Theil"]].mean()
    matriz = matriz.loc[[m for m in modelos_orden if m in matriz.index]]
    # % de barras donde cada modelo le gana claramente a la persistencia (U < 0,98)
    matriz["barras_que_gana_%"] = met.groupby("modelo")["U_Theil"].apply(lambda u: (u < 0.98).mean() * 100)
    matriz.to_csv(carpeta / "matriz_modelos_metricas.csv", float_format="%.3f")
    # Tabla de R² por barra (pedida por el profesor)
    tabla_r2 = met.pivot(index="barra", columns="modelo", values="R2")[modelos_orden]
    tabla_r2.to_csv(carpeta / "tabla_R2.csv", float_format="%.3f")

    if args.todas:
        graficar_distribucion_u(met, modelos_orden, h, carpeta / "distribucion_U_Theil.png")
    else:
        for barra in pred["barra"].unique():
            graficar_barra(barra, pred[pred["barra"] == barra], met[met["barra"] == barra],
                           modelos_orden, h, carpeta / f"pronostico_{barra.strip('_')}.png")
        graficar_mapa(met, modelos_orden, h, carpeta / "mapa_U_Theil.png")

    print(f"\nEntrenamiento {inicio:%Y-%m-%d} a {corte:%Y-%m-%d}, prueba desde {corte:%Y-%m-%d}, "
          f"horizonte {h} día(s)\n")
    print("Matriz modelos × métricas (promedio de las barras):")
    print(matriz.round(3).to_string())
    if not args.todas:
        print("\nR² por barra:")
        print(tabla_r2.round(3).to_string())
    else:
        print(f"\n{met['barra'].nunique()} barras evaluadas. Mediana de la U de Theil por modelo:")
        print(met.groupby("modelo")["U_Theil"].median().loc[matriz.index].round(3).to_string())
    print(f"\nArchivos en {carpeta}/")


if __name__ == "__main__":
    main()
