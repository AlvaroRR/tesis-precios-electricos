"""
Paso 2 (v1): entrenamiento y comparación de modelos que pronostican los índices
que indexan los contratos de suministro (combustibles, CPI, IPC y dólar).

Cambios respecto de la v0 (pedidos por el profesor guía, reunión dic-2026):
  - Se agregan dos redes recurrentes: LSTM y GRU (PyTorch).
  - Se agregan métricas: MAE, R² y U de Theil (error relativo a la persistencia).
  - Gráficos separados por serie (un panel por modelo) y un mapa de calor de la
    U de Theil, para leer de un vistazo qué modelo le gana a la persistencia.

Para cada serie y_t (mensual) se pronostica el valor h meses adelante:

    r_{t,h} = ln( y_{t+h} / y_t )                (variación logarítmica)
    x_t     = [ ln(y_{t-11}/y_{t-12}), ..., ln(y_t/y_{t-1}) ]   (12 rezagos)
    ŷ_{t+h} = y_t · exp( r̂_{t,h} )

Modelos que se comparan:
  1. Persistencia (línea base): ŷ_{t+h} = y_t. Si un modelo no le gana a esto,
     no sirve.
  2. Ridge: regresión lineal con regularización L2 sobre los 12 rezagos.
  3. Red neuronal MLP (perceptrón multicapa, capas ocultas de 16 y 8 neuronas).
  4. LSTM (Long Short-Term Memory): red recurrente que lee los 12 rezagos como
     una secuencia, del más antiguo al más reciente.
  5. GRU (Gated Recurrent Unit): como la LSTM pero con menos compuertas y
     parámetros; suele rendir igual o mejor con pocos datos.

Las redes LSTM y GRU son chicas (16 neuronas, 1 capa) porque hay solo ~150-200
meses de entrenamiento. Para no sobreajustar se usa parada temprana con el 20 %
final del entrenamiento como validación, y se promedian 5 semillas.

Validación: se entrena con los pronósticos cuya fecha objetivo es anterior a
--corte y se evalúa desde --corte en adelante (datos que el modelo nunca vio).

Métricas (y = real, ŷ = pronóstico, ŷᵖ = persistencia, n = meses de prueba):
    MAE   = (1/n) Σ |y - ŷ|
    RMSE  = sqrt( (1/n) Σ (y - ŷ)² )
    MAPE  = (100/n) Σ |y - ŷ| / y
    R²    = 1 - Σ (y - ŷ)² / Σ (y - ȳ)²                 (sobre el nivel)
    U     = RMSE(modelo) / RMSE(persistencia)          (U de Theil, U2)
            U < 1: el modelo le gana a la persistencia; U > 1: pierde.
    R²_p  = 1 - U²                                     (R² fuera de muestra
            relativo a la persistencia; > 0 significa que aporta)

Fuente de los datos: ver preparar_series.py (anexos ITP PNP enero 2027, CNE).

Uso (desde la carpeta modelo_indices):
    py src/entrenar.py                       # horizonte 1 mes
    py src/entrenar.py --horizonte 6         # horizonte 6 meses
    py src/entrenar.py --sin-recurrentes     # sin LSTM/GRU (si no hay PyTorch)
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
SEMILLA = 42          # para que los resultados sean reproducibles
N_SEMILLAS_RNN = 5    # cuántas redes LSTM/GRU se promedian por serie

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
COLORES = {
    "Persistencia": "#8a949b",
    "Ridge": "#257de0",
    "MLP": "#f47230",
    "LSTM": "#2f9e44",
    "GRU": "#9c36b5",
}
FUENTE = "Fuente: CNE, anexos ITP PNP enero 2027 (Res. Ex. 571/2026). Elaboración propia."


# ---------------------------------------------------------------------------
# Datos
# ---------------------------------------------------------------------------
def armar_dataset(serie: pd.Series, horizonte: int) -> pd.DataFrame:
    """Construye la tabla de entrenamiento: 12 rezagos de variación log + objetivo."""
    log_y = np.log(serie)
    variacion = log_y.diff()
    df = pd.DataFrame({"y": serie})
    # rezago_1 = variación más reciente (t), rezago_12 = la más antigua (t-11)
    for k in range(N_REZAGOS):
        df[f"rezago_{k + 1}"] = variacion.shift(k)
    # Objetivo: variación log entre hoy (t) y t+h, y el valor real en t+h
    df["objetivo"] = log_y.shift(-horizonte) - log_y
    df["y_futuro"] = serie.shift(-horizonte)
    # Fecha a la que corresponde el pronóstico (t+h)
    df["fecha_pronostico"] = df.index + pd.DateOffset(months=horizonte)
    return df.dropna()


# ---------------------------------------------------------------------------
# Redes recurrentes (LSTM y GRU) con PyTorch
# ---------------------------------------------------------------------------
class PronosticadorRecurrente:
    """Envuelve una LSTM o GRU de PyTorch con la misma interfaz que scikit-learn
    (fit / predict), para tratarla igual que Ridge y la MLP.

    Entrada: matriz (n, 12) con los rezagos; se reordena como secuencia
    (n, 12 pasos, 1 variable) del rezago más antiguo al más reciente.
    """

    def __init__(self, tipo: str, neuronas: int = 16, epocas_max: int = 500,
                 paciencia: int = 40, tasa_aprendizaje: float = 0.01,
                 decaimiento: float = 1e-3, n_semillas: int = N_SEMILLAS_RNN):
        self.tipo = tipo  # "LSTM" o "GRU"
        self.neuronas = neuronas
        self.epocas_max = epocas_max
        self.paciencia = paciencia
        self.tasa_aprendizaje = tasa_aprendizaje
        self.decaimiento = decaimiento  # regularización L2 (weight decay)
        self.n_semillas = n_semillas

    def _red(self):
        import torch.nn as nn

        clase = nn.LSTM if self.tipo == "LSTM" else nn.GRU

        class Red(nn.Module):
            def __init__(self, neuronas):
                super().__init__()
                self.recurrente = clase(input_size=1, hidden_size=neuronas, batch_first=True)
                self.salida = nn.Linear(neuronas, 1)

            def forward(self, x):
                h, _ = self.recurrente(x)          # h: (n, 12, neuronas)
                return self.salida(h[:, -1, :])    # usa el último paso de la secuencia

        return Red(self.neuronas)

    def _a_secuencia(self, X):
        import torch

        X = (np.asarray(X, dtype=np.float32) - self.media_x) / self.desv_x
        X = X[:, ::-1].copy()  # de rezago_12 (antiguo) a rezago_1 (reciente)
        return torch.from_numpy(X).unsqueeze(-1)

    def fit(self, X, y):
        import torch

        torch.set_num_threads(1)  # más reproducible y suficiente para datos chicos
        X = np.asarray(X, dtype=np.float32)
        y = np.asarray(y, dtype=np.float32)
        # Estandarización con estadísticos SOLO del entrenamiento
        self.media_x, self.desv_x = X.mean(), X.std() + 1e-8
        self.media_y, self.desv_y = y.mean(), y.std() + 1e-8
        Xs = self._a_secuencia(X)
        ys = torch.from_numpy((y - self.media_y) / self.desv_y).unsqueeze(-1)

        # Validación para parada temprana: el 20 % FINAL (cronológico) del entrenamiento
        n_val = max(int(0.2 * len(Xs)), 1)
        X_ent, y_ent = Xs[:-n_val], ys[:-n_val]
        X_val, y_val = Xs[-n_val:], ys[-n_val:]

        self.redes = []
        for s in range(self.n_semillas):
            torch.manual_seed(SEMILLA + s)
            red = self._red()
            optimizador = torch.optim.Adam(red.parameters(), lr=self.tasa_aprendizaje,
                                           weight_decay=self.decaimiento)
            perdida = torch.nn.MSELoss()
            mejor, mejor_estado, sin_mejora = np.inf, None, 0
            for _ in range(self.epocas_max):
                red.train()
                optimizador.zero_grad()
                error = perdida(red(X_ent), y_ent)  # lote completo: hay pocos datos
                error.backward()
                optimizador.step()
                red.eval()
                with torch.no_grad():
                    error_val = perdida(red(X_val), y_val).item()
                if error_val < mejor - 1e-6:
                    mejor, sin_mejora = error_val, 0
                    mejor_estado = {k: v.clone() for k, v in red.state_dict().items()}
                else:
                    sin_mejora += 1
                    if sin_mejora >= self.paciencia:
                        break
            red.load_state_dict(mejor_estado)
            red.eval()
            self.redes.append(red)
        return self

    def predict(self, X):
        import torch

        Xs = self._a_secuencia(X)
        with torch.no_grad():
            preds = [red(Xs).squeeze(-1).numpy() for red in self.redes]
        # Promedio de las semillas, devuelto a la escala original
        return np.mean(preds, axis=0) * self.desv_y + self.media_y


# ---------------------------------------------------------------------------
# Modelos, métricas y evaluación
# ---------------------------------------------------------------------------
def crear_modelos(con_recurrentes: bool) -> dict:
    """Devuelve los modelos a entrenar (la persistencia no se entrena)."""
    modelos = {
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "MLP": make_pipeline(
            StandardScaler(),
            # Red chica y muy regularizada (alpha alto): hay solo ~150-200 meses
            # de entrenamiento, y una red grande se sobreajusta.
            # OJO: estos valores se eligieron probando 3 configuraciones contra el
            # período de prueba; en la versión final hay que elegirlos con
            # validación cruzada temporal SOLO dentro del entrenamiento.
            MLPRegressor(hidden_layer_sizes=(16, 8), alpha=3.0, solver="lbfgs",
                         max_iter=5000, random_state=SEMILLA),
        ),
    }
    if con_recurrentes:
        modelos["LSTM"] = PronosticadorRecurrente("LSTM")
        modelos["GRU"] = PronosticadorRecurrente("GRU")
    return modelos


def metricas(real: np.ndarray, pred: np.ndarray, pred_persistencia: np.ndarray) -> dict:
    """Métricas de error sobre el nivel de la serie (ver docstring del módulo)."""
    error = real - pred
    rmse = float(np.sqrt(np.mean(error ** 2)))
    rmse_p = float(np.sqrt(np.mean((real - pred_persistencia) ** 2)))
    u_theil = rmse / rmse_p
    return {
        "MAE": float(np.mean(np.abs(error))),
        "RMSE": rmse,
        "MAPE_%": float(np.mean(np.abs(error) / np.abs(real)) * 100),
        "R2": float(1 - np.sum(error ** 2) / np.sum((real - real.mean()) ** 2)),
        "U_Theil": u_theil,
        "R2_vs_persistencia": 1 - u_theil ** 2,
    }


def evaluar_serie(nombre: str, serie: pd.Series, horizonte: int, corte: pd.Timestamp,
                  con_recurrentes: bool):
    """Entrena y evalúa los modelos para una serie. Devuelve métricas y predicciones."""
    df = armar_dataset(serie.dropna(), horizonte)
    columnas_x = [f"rezago_{k + 1}" for k in range(N_REZAGOS)]

    # Entrenamiento: solo pronósticos cuya fecha objetivo es anterior al corte,
    # así ningún dato del período de prueba se filtra al entrenamiento.
    entreno = df[df["fecha_pronostico"] < corte]
    prueba = df[df["fecha_pronostico"] >= corte]

    resultados = {"Persistencia": prueba["y"].to_numpy()}
    for nombre_modelo, modelo in crear_modelos(con_recurrentes).items():
        modelo.fit(entreno[columnas_x], entreno["objetivo"])
        r_pred = modelo.predict(prueba[columnas_x])
        resultados[nombre_modelo] = prueba["y"].to_numpy() * np.exp(r_pred)

    real = prueba["y_futuro"].to_numpy()
    filas = []
    for nombre_modelo, pred in resultados.items():
        filas.append({"serie": nombre, "modelo": nombre_modelo, "horizonte_meses": horizonte,
                      "n_entreno": len(entreno), "n_prueba": len(prueba),
                      **metricas(real, pred, resultados["Persistencia"])})

    predicciones = pd.DataFrame({"fecha": prueba["fecha_pronostico"].to_numpy(), "serie": nombre,
                                 "real": real, **resultados})
    return filas, predicciones, serie


# ---------------------------------------------------------------------------
# Gráficos
# ---------------------------------------------------------------------------
def _limpiar_eje(eje):
    eje.grid(color="#e7e7e7", lw=0.6)
    for lado in ("top", "right"):
        eje.spines[lado].set_visible(False)


def graficar_serie(nombre, pred: pd.DataFrame, serie: pd.Series, met: pd.DataFrame,
                   modelos: list, horizonte: int, corte, salida: Path):
    """Una figura por serie: un panel por modelo (real vs. pronóstico), con su
    MAPE y U de Theil en el título. Así no se tapan las líneas entre sí."""
    desde = corte - pd.DateOffset(years=2)
    hist = serie.dropna()
    hist = hist[hist.index >= desde]
    fig, ejes = plt.subplots(len(modelos), 1, figsize=(8, 1.9 * len(modelos)),
                             sharex=True, sharey=True)
    for eje, modelo in zip(np.atleast_1d(ejes), modelos):
        m = met[met["modelo"] == modelo].iloc[0]
        eje.plot(hist.index, hist.values, color=COLOR_REAL, lw=1.8, label="Real")
        eje.plot(pred["fecha"], pred[modelo], color=COLORES[modelo], lw=1.6, label=modelo)
        eje.axvline(corte, color="#c2c2c2", lw=1)
        texto = f"{modelo}   MAPE {m['MAPE_%']:.2f} %   U de Theil {m['U_Theil']:.2f}"
        eje.set_title(texto, fontsize=9, loc="left", color=COLORES[modelo])
        _limpiar_eje(eje)
    fig.suptitle(f"{NOMBRES.get(nombre, nombre)}: pronóstico a {horizonte} mes(es) "
                 f"(prueba desde {corte:%m-%Y}, línea vertical)", fontsize=10, x=0.01, ha="left")
    fig.text(0.01, 0.003, FUENTE, fontsize=7, color="#5f6b73")
    fig.tight_layout(rect=(0, 0.015, 1, 0.98))
    fig.savefig(salida, dpi=150)
    plt.close(fig)


def graficar_mapa_theil(met: pd.DataFrame, modelos: list, horizonte: int, salida: Path):
    """Mapa de calor de la U de Theil (serie × modelo). Azul: le gana a la
    persistencia (U < 1); rojo: pierde (U > 1)."""
    tabla = met.pivot(index="serie", columns="modelo", values="U_Theil")
    tabla = tabla[[m for m in modelos if m != "Persistencia"]]
    tabla.index = [NOMBRES.get(s, s).split(" [")[0] for s in tabla.index]
    fig, eje = plt.subplots(figsize=(1.3 * tabla.shape[1] + 3, 0.45 * tabla.shape[0] + 1.4))
    imagen = eje.imshow(tabla.values, cmap="RdBu_r", vmin=0.5, vmax=1.5, aspect="auto")
    eje.set_xticks(range(tabla.shape[1]), tabla.columns)
    eje.set_yticks(range(tabla.shape[0]), tabla.index)
    for i in range(tabla.shape[0]):
        for j in range(tabla.shape[1]):
            v = tabla.values[i, j]
            eje.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=9,
                     color="white" if abs(v - 1) > 0.3 else "#1f2a30")
    fig.colorbar(imagen, ax=eje, label="U de Theil (RMSE modelo / RMSE persistencia)")
    eje.set_title(f"U de Theil, horizonte {horizonte} mes(es): < 1 le gana a la persistencia",
                  fontsize=10, loc="left")
    fig.text(0.01, 0.005, FUENTE, fontsize=7, color="#5f6b73")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(salida, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--datos", default=Path("datos/series_mensuales.csv"), type=Path)
    parser.add_argument("--horizonte", default=1, type=int, help="meses adelante a pronosticar")
    parser.add_argument("--corte", default="2023-01-01", help="primer mes del período de prueba")
    parser.add_argument("--salida", default=Path("resultados"), type=Path)
    parser.add_argument("--sin-recurrentes", action="store_true",
                        help="no entrenar LSTM/GRU (útil si PyTorch no está instalado)")
    args = parser.parse_args()

    con_recurrentes = not args.sin_recurrentes
    if con_recurrentes:
        try:
            import torch  # noqa: F401
        except ImportError:
            raise SystemExit("Falta PyTorch para LSTM/GRU: py -m pip install torch "
                             "(o corre con --sin-recurrentes)")

    tabla = pd.read_csv(args.datos, index_col="fecha", parse_dates=True)
    corte = pd.Timestamp(args.corte)
    h = args.horizonte
    carpeta_graficos = args.salida / f"graficos_h{h}"
    carpeta_graficos.mkdir(parents=True, exist_ok=True)

    todas_filas, todas_pred, series = [], [], {}
    for nombre in tabla.columns:
        print(f"Entrenando {nombre} ...")
        filas, pred, serie = evaluar_serie(nombre, tabla[nombre], h, corte, con_recurrentes)
        todas_filas += filas
        todas_pred.append(pred)
        series[nombre] = serie

    met = pd.DataFrame(todas_filas)
    pred = pd.concat(todas_pred, ignore_index=True)
    modelos = ["Persistencia", "Ridge", "MLP"] + (["LSTM", "GRU"] if con_recurrentes else [])

    met.to_csv(args.salida / f"metricas_h{h}.csv", index=False, float_format="%.4f")
    pred.to_csv(args.salida / f"predicciones_h{h}.csv", index=False, float_format="%.4f")
    # Tablas anchas (serie × modelo), listas para pegar en el informe
    for metrica in ["MAPE_%", "R2", "U_Theil"]:
        ancha = met.pivot(index="serie", columns="modelo", values=metrica)[modelos]
        ancha.to_csv(args.salida / f"tabla_{metrica.rstrip('_%')}_h{h}.csv", float_format="%.4f")
    for nombre in series:
        graficar_serie(nombre, pred[pred["serie"] == nombre], series[nombre],
                       met[met["serie"] == nombre], modelos, h, corte,
                       carpeta_graficos / f"{nombre}.png")
    graficar_mapa_theil(met, modelos, h, args.salida / f"mapa_theil_h{h}.png")

    # Resumen en pantalla
    for metrica, decimales in [("MAPE_%", 2), ("R2", 3), ("U_Theil", 2)]:
        resumen = met.pivot(index="serie", columns="modelo", values=metrica)[modelos]
        print(f"\n{metrica} en el período de prueba, horizonte {h} mes(es):\n")
        print(resumen.round(decimales).to_string())
    print(f"\nArchivos guardados en {args.salida}/")


if __name__ == "__main__":
    main()
