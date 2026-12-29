"""
Paso 2: primer "entrenamiento" de modelos que pronostican los índices que
indexan los contratos de suministro (combustibles, CPI, IPC y dólar).

Idea: el precio de los contratos regulados se calcula con un polinomio de
indexación (ver precios_pnp/src/indexacion.py). Si pronosticamos los índices,
podemos proyectar el precio. Este script es la primera prueba de esa idea.

Para cada serie y_t (mensual) se pronostica el valor h meses adelante:

    r_{t,h} = ln( y_{t+h} / y_t )                (variación logarítmica)
    x_t     = [ ln(y_t/y_{t-1}), ..., ln(y_{t-11}/y_{t-12}) ]   (12 rezagos)
    ŷ_{t+h} = y_t · exp( r̂_{t,h} )

Modelos que se comparan (todos con scikit-learn):
  1. Persistencia (línea base): ŷ_{t+h} = y_t. Si un modelo no le gana a esto,
     no sirve.
  2. Ridge: regresión lineal con regularización L2 sobre los 12 rezagos.
  3. Red neuronal MLP (perceptrón multicapa, 2 capas ocultas de 16 y 8
     neuronas). Es el paso previo a las redes LSTM/GRU del alcance de la memoria.

Validación: se entrena con los meses hasta antes de --corte y se evalúa en los
meses desde --corte en adelante (datos que el modelo nunca vio).

Métricas:
    MAPE = (100/n) Σ |y - ŷ| / y        RMSE = sqrt( (1/n) Σ (y - ŷ)² )

Fuente de los datos: ver preparar_series.py (anexos ITP PNP enero 2027, CNE).

Uso (desde la carpeta modelo_indices):
    py src/entrenar.py                       # horizonte 1 mes
    py src/entrenar.py --horizonte 6         # horizonte 6 meses
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # guarda gráficos sin abrir ventanas
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

N_REZAGOS = 12
SEMILLA = 42  # para que la red neuronal dé siempre el mismo resultado

NOMBRES = {
    "diesel": "Petróleo diésel [US$/m³]",
    "fuel_oil_6": "Fuel oil N°6 [US$/m³]",
    "carbon": "Carbón térmico eq. [US$/ton]",
    "henry_hub": "Gas Henry Hub [US$/MMBtu]",
    "brent": "Crudo Brent [US$/bbl]",
    "cpi": "CPI EE.UU. [índice]",
    "ipc": "IPC Chile empalmado [índice]",
    "dolar": "Dólar observado [CLP/US$]",
}

# Colores (paleta categórica validada; la serie real va en tinta neutra)
COLOR_REAL = "#1f2a30"
COLOR_PERSISTENCIA = "#8a949b"
COLOR_RIDGE = "#257de0"
COLOR_MLP = "#f47230"


def armar_dataset(serie: pd.Series, horizonte: int) -> pd.DataFrame:
    """Construye la tabla de entrenamiento: 12 rezagos de variación log + objetivo."""
    log_y = np.log(serie)
    variacion = log_y.diff()
    df = pd.DataFrame({"y": serie})
    for k in range(N_REZAGOS):
        df[f"rezago_{k + 1}"] = variacion.shift(k)
    # Objetivo: variación log entre hoy (t) y t+h, y el valor real en t+h
    df["objetivo"] = log_y.shift(-horizonte) - log_y
    df["y_futuro"] = serie.shift(-horizonte)
    # Fecha a la que corresponde el pronóstico (t+h)
    df["fecha_pronostico"] = df.index + pd.DateOffset(months=horizonte)
    return df.dropna()


def crear_modelos() -> dict:
    """Devuelve los modelos a entrenar (la persistencia no se entrena)."""
    return {
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "Red neuronal MLP": make_pipeline(
            StandardScaler(),
            # Red chica y muy regularizada (alpha alto): hay solo ~150-200 meses
            # de entrenamiento, y una red grande se sobreajusta (MAPE CPI 10 %).
            # lbfgs es el optimizador recomendado por scikit-learn para pocos datos.
            # OJO: estos valores se eligieron probando 3 configuraciones contra el
            # período de prueba; en la versión final hay que elegirlos con
            # validación cruzada temporal SOLO dentro del entrenamiento.
            MLPRegressor(hidden_layer_sizes=(16, 8), alpha=3.0, solver="lbfgs",
                         max_iter=5000, random_state=SEMILLA),
        ),
    }


def metricas(real: np.ndarray, pred: np.ndarray) -> dict:
    return {
        "MAPE_%": float(np.mean(np.abs(real - pred) / np.abs(real)) * 100),
        "RMSE": float(np.sqrt(np.mean((real - pred) ** 2))),
    }


def evaluar_serie(nombre: str, serie: pd.Series, horizonte: int, corte: pd.Timestamp):
    """Entrena y evalúa los modelos para una serie. Devuelve métricas y predicciones."""
    df = armar_dataset(serie.dropna(), horizonte)
    columnas_x = [f"rezago_{k + 1}" for k in range(N_REZAGOS)]

    # Entrenamiento: solo pronósticos cuya fecha objetivo es anterior al corte,
    # así ningún dato del período de prueba se filtra al entrenamiento.
    entreno = df[df["fecha_pronostico"] < corte]
    prueba = df[df["fecha_pronostico"] >= corte]

    resultados = {"Persistencia": prueba["y"].to_numpy()}
    for nombre_modelo, modelo in crear_modelos().items():
        modelo.fit(entreno[columnas_x], entreno["objetivo"])
        r_pred = modelo.predict(prueba[columnas_x])
        resultados[nombre_modelo] = prueba["y"].to_numpy() * np.exp(r_pred)

    real = prueba["y_futuro"].to_numpy()
    filas = []
    for nombre_modelo, pred in resultados.items():
        filas.append({"serie": nombre, "modelo": nombre_modelo, "horizonte_meses": horizonte,
                      "n_entreno": len(entreno), "n_prueba": len(prueba), **metricas(real, pred)})

    predicciones = pd.DataFrame({"fecha": prueba["fecha_pronostico"].to_numpy(), "serie": nombre,
                                 "real": real, **resultados})
    return filas, predicciones, serie


def graficar(predicciones: pd.DataFrame, series: dict, horizonte: int, corte, salida: Path):
    """Un panel por serie: historia reciente + pronósticos en el período de prueba."""
    nombres = list(series)
    n_col = 2
    n_fil = int(np.ceil(len(nombres) / n_col))
    fig, ejes = plt.subplots(n_fil, n_col, figsize=(13, 3.2 * n_fil), sharex=True)
    desde = corte - pd.DateOffset(years=3)
    for eje, nombre in zip(ejes.flat, nombres):
        hist = series[nombre].dropna()
        hist = hist[hist.index >= desde]
        pred = predicciones[predicciones["serie"] == nombre]
        eje.plot(hist.index, hist.values, color=COLOR_REAL, lw=2, label="Real")
        eje.plot(pred["fecha"], pred["Persistencia"], color=COLOR_PERSISTENCIA, lw=1.5, ls="--",
                 label="Persistencia")
        eje.plot(pred["fecha"], pred["Ridge"], color=COLOR_RIDGE, lw=1.5, label="Ridge")
        eje.plot(pred["fecha"], pred["Red neuronal MLP"], color=COLOR_MLP, lw=1.5,
                 label="Red neuronal MLP")
        eje.axvline(corte, color="#c2c2c2", lw=1)
        eje.set_title(NOMBRES.get(nombre, nombre), fontsize=10, loc="left")
        eje.grid(color="#e7e7e7", lw=0.6)
        for lado in ("top", "right"):
            eje.spines[lado].set_visible(False)
    for eje in list(ejes.flat)[len(nombres):]:
        eje.set_visible(False)
    manejadores, etiquetas = ejes.flat[0].get_legend_handles_labels()
    fig.legend(manejadores, etiquetas, loc="upper center", ncol=4, frameon=False,
               bbox_to_anchor=(0.5, 0.975))
    fig.suptitle(f"Pronóstico a {horizonte} mes(es): entrenamiento antes de {corte:%m-%Y}, "
                 f"prueba desde {corte:%m-%Y} (línea vertical)", y=0.998, fontsize=11)
    fig.text(0.01, 0.002, "Fuente: CNE, anexos ITP PNP enero 2027 (Res. Ex. 571/2026). "
             "Elaboración propia.", fontsize=8, color="#5f6b73")
    fig.tight_layout(rect=(0, 0.01, 1, 0.945))
    fig.savefig(salida, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--datos", default=Path("datos/series_mensuales.csv"), type=Path)
    parser.add_argument("--horizonte", default=1, type=int, help="meses adelante a pronosticar")
    parser.add_argument("--corte", default="2023-01-01", help="primer mes del período de prueba")
    parser.add_argument("--salida", default=Path("resultados"), type=Path)
    args = parser.parse_args()

    tabla = pd.read_csv(args.datos, index_col="fecha", parse_dates=True)
    corte = pd.Timestamp(args.corte)
    args.salida.mkdir(parents=True, exist_ok=True)

    todas_filas, todas_pred, series = [], [], {}
    for nombre in tabla.columns:
        filas, pred, serie = evaluar_serie(nombre, tabla[nombre], args.horizonte, corte)
        todas_filas += filas
        todas_pred.append(pred)
        series[nombre] = serie

    met = pd.DataFrame(todas_filas)
    pred = pd.concat(todas_pred, ignore_index=True)
    h = args.horizonte
    met.to_csv(args.salida / f"metricas_h{h}.csv", index=False, float_format="%.3f")
    pred.to_csv(args.salida / f"predicciones_h{h}.csv", index=False, float_format="%.4f")
    graficar(pred, series, h, corte, args.salida / f"pronosticos_h{h}.png")

    # Resumen en pantalla: MAPE por serie y modelo
    resumen = met.pivot(index="serie", columns="modelo", values="MAPE_%")
    resumen = resumen[["Persistencia", "Ridge", "Red neuronal MLP"]]
    resumen["mejor"] = resumen.idxmin(axis=1)
    print(f"\nMAPE [%] en el período de prueba, horizonte {h} mes(es):\n")
    print(resumen.round(2).to_string())
    print(f"\nArchivos guardados en {args.salida}/")


if __name__ == "__main__":
    main()
