r"""
Pronóstico del precio de contrato de clientes libres (PMM VL de la CNE) a 1-27 meses.

Mismo esquema que modelo_cmg\src\entrenar_cmg.py:
  modelos  : persistencia (base), Ridge, MLP (16, 8) y, con --con-redes, LSTM, GRU y CNN 1D
             (redes.py del modelo CMg, PyTorch)
  métricas : MAE, RMSE, sMAPE, R² y U de Theil (RMSE del modelo / RMSE de la persistencia;
             U < 1 = el modelo le gana a no hacer nada)
  estrategia: directa, un modelo por horizonte h, objetivo = PMM VL_{t+h} (nivel)

Datos
  * PMM VL ($/kWh, reales a la fecha de publicación): CNE, "Precio Medio de Mercado", publicación
    dic-2026 (datos\pmm_cne_historico.csv del simulador). Se indexa por el ÚLTIMO mes de la ventana
    de 4 meses (p. ej. jun-sep 2026 -> 2026-09).
  * Índices (dólar, IPC, CPI, Brent, carbón, Henry Hub): anexos ITP PNP CNE
    (modelo_indices\datos\series_mensuales.csv), con 1 mes de rezago (lo ya publicado en t).

Entrada por origen t: los últimos 12 valores del PMM VL relativos a y_t + variación de 12 meses (log)
de cada índice. Objetivo: cambio y_{t+h} - y_t; el pronóstico es y_t + cambio.

Prueba: objetivos desde 2024-07 (después del cambio de régimen de 2023, cuando el PMM LP salta
por la entrada de los contratos nuevos). Con tan pocos datos mensuales (~100) se usan modelos
chicos y muy regularizados; los resultados deben leerse con cuidado.

Uso (desde la carpeta modelo_pmm):
    py src\entrenar_pmm.py                 (persistencia, Ridge y MLP; rápido)
    py src\entrenar_pmm.py --con-redes     (agrega LSTM, GRU y CNN; necesita torch)
Salidas en resultados\: metricas_pmm.csv, predicciones_prueba.csv, pronostico_pmm.csv, gráficos.
"""
import argparse
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
TESIS = RAIZ.parent
SEMILLA = 42
LARGO = 12                                   # meses de historia que ve cada modelo
HORIZONTES_EVAL = [1, 3, 6, 12, 24]
H_MAX = 27                                   # sep-2026 + 27 = dic-2028
INICIO_PRUEBA = "2024-07"
INDICES = ["dolar", "ipc", "cpi", "brent", "carbon", "henry_hub"]
MESES = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto "
                                         "septiembre octubre noviembre diciembre".split())}


def leer_pmm(ruta):
    """Serie mensual del PMM VL indexada por el último mes de la ventana."""
    d = pd.read_csv(ruta)
    fin = d.ventana.str.extract(r"([A-Za-zé]+)\s+(\d{4})\s*$")     # último "Mes AAAA" de la ventana
    d["mes"] = pd.to_datetime([f"{a}-{MESES[m.lower()]:02d}-01" for m, a in fin.itertuples(index=False)])
    # la publicación del 08-04-2026 dice "Octubre 2025 - Enero 2025" (error de tipeo: es 2026)
    d.loc[d.ventana.str.contains("Octubre 2025 - Enero 2025"), "mes"] = pd.Timestamp("2026-01-01")
    return d.drop_duplicates("mes", keep="last").set_index("mes").pmm_vl.asfreq("MS")


def leer_indices(ruta):
    s = pd.read_csv(ruta, parse_dates=["fecha"]).set_index("fecha")[INDICES]
    return np.log(s).diff(12)                # variación anual (log)


def armar_dataset(pmm, indices, h):
    df = pd.DataFrame({"y": pmm})
    df["nivel"] = pmm                      # y_t
    for k in range(LARGO):
        # historia relativa al valor actual: y_{t-k} - y_t (así el modelo aprende cambios y no
        # extrapola niveles que nunca vio)
        df[f"rezago_{k}"] = pmm.shift(k) - pmm
    mes_ant = df.index - pd.DateOffset(months=1)
    for c in INDICES:
        df[c] = indices[c].reindex(mes_ant).to_numpy()
    df["objetivo"] = pmm.shift(-h) - pmm   # cambio a h meses: y_{t+h} - y_t
    df["fecha_obj"] = df.index + pd.DateOffset(months=h)
    return df


def columnas():
    tab = [f"rezago_{k}" for k in range(LARGO)] + INDICES
    sec = [f"rezago_{k}" for k in reversed(range(LARGO))] + INDICES
    return tab, sec


def crear_modelos(con_redes):
    m = {
        "Ridge": (make_pipeline(StandardScaler(), Ridge(alpha=10.0)), "tab"),
        "MLP": (make_pipeline(StandardScaler(), MLPRegressor(
            hidden_layer_sizes=(16, 8), alpha=3.0, solver="lbfgs", max_iter=5000,
            random_state=SEMILLA)), "tab"),
    }
    if con_redes:
        sys.path.insert(0, str(TESIS / "modelo_cmg" / "src"))
        from redes import PronosticadorProfundo
        for tipo in ("LSTM", "GRU", "CNN"):
            m[tipo] = (PronosticadorProfundo(tipo, LARGO), "sec")
    return m


def metricas(y, p, p_pers):
    e = y - p
    rmse = float(np.sqrt(np.mean(e ** 2)))
    return {"MAE": float(np.mean(np.abs(e))), "RMSE": rmse,
            "sMAPE_%": float(np.mean(np.abs(e) / ((np.abs(y) + np.abs(p)) / 2)) * 100),
            "R2": float(1 - np.sum(e ** 2) / np.sum((y - y.mean()) ** 2)),
            "U_Theil": rmse / float(np.sqrt(np.mean((y - p_pers) ** 2)))}


def evaluar(pmm, indices, con_redes):
    tab, sec = columnas()
    filas, preds = [], []
    for h in HORIZONTES_EVAL:
        df = armar_dataset(pmm, indices, h).dropna()
        ent = df[df.fecha_obj < INICIO_PRUEBA]
        pru = df[df.fecha_obj >= INICIO_PRUEBA]
        base = pru.nivel.to_numpy()
        y, p_pers = base + pru.objetivo.to_numpy(), base
        res = {"Persistencia": p_pers}
        for nombre, (modelo, tipo) in crear_modelos(con_redes).items():
            cols = tab if tipo == "tab" else sec
            modelo.fit(ent[cols].to_numpy(), ent.objetivo.to_numpy())
            res[nombre] = base + modelo.predict(pru[cols].to_numpy())
        for nombre, p in res.items():
            filas.append({"h": h, "modelo": nombre, "n_entrenamiento": len(ent),
                          "n_prueba": len(pru), **metricas(y, p, p_pers)})
            preds.append(pd.DataFrame({"h": h, "modelo": nombre, "fecha_obj": pru.fecha_obj,
                                       "real": y, "pronostico": p}))
    return pd.DataFrame(filas), pd.concat(preds)


def pronosticar(pmm, indices, con_redes):
    """Entrena con todo y pronostica desde el último mes disponible, h = 1..H_MAX."""
    tab, sec = columnas()
    origen = pmm.dropna().index[-1]
    filas = []
    for h in range(1, H_MAX + 1):
        df = armar_dataset(pmm, indices, h)
        ent = df.dropna()
        x = df.loc[[origen]]
        fecha = origen + pd.DateOffset(months=h)
        base = float(x.nivel.iloc[0])
        filas.append({"mes": fecha, "modelo": "Persistencia", "pmm_vl": base})
        for nombre, (modelo, tipo) in crear_modelos(con_redes).items():
            cols = tab if tipo == "tab" else sec
            modelo.fit(ent[cols].to_numpy(), ent.objetivo.to_numpy())
            filas.append({"mes": fecha, "modelo": nombre,
                          "pmm_vl": base + float(modelo.predict(x[cols].to_numpy())[0])})
    return pd.DataFrame(filas)


def graficar(pmm, pron, met, salida):
    fig, ejes = plt.subplots(1, 2, figsize=(13, 4.5))
    ax = ejes[0]
    ax.plot(pmm.index, pmm, color="black", lw=2, label="PMM VL real (CNE)")
    for nombre, g in pron.groupby("modelo"):
        ax.plot(g.mes, g.pmm_vl, lw=1.4, label=nombre)
    ax.set_ylabel("$/kWh")
    ax.set_title("Precio medio de contratos de clientes libres: historia y pronóstico")
    ax.legend(fontsize=8, frameon=False)
    ax = ejes[1]
    for nombre, g in met[met.modelo != "Persistencia"].groupby("modelo"):
        ax.plot(g.h, g.U_Theil, marker="o", label=nombre)
    ax.axhline(1, color="grey", ls="--", lw=1)
    ax.set_xlabel("horizonte (meses)")
    ax.set_ylabel("U de Theil (< 1 gana a persistencia)")
    ax.set_title("Desempeño en prueba (objetivos desde jul-2024)")
    ax.legend(fontsize=8, frameon=False)
    for a in ejes:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(salida, dpi=150)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--pmm", default=str(TESIS / "simulador" / "datos" / "pmm_cne_historico.csv"))
    a.add_argument("--indices", default=str(TESIS / "modelo_indices" / "datos" / "series_mensuales.csv"))
    a.add_argument("--con-redes", action="store_true")
    args = a.parse_args()
    pmm, indices = leer_pmm(args.pmm), leer_indices(args.indices)
    print(f"PMM VL: {pmm.index[0]:%Y-%m} a {pmm.index[-1]:%Y-%m}, {pmm.notna().sum()} meses")

    out = RAIZ / "resultados"
    out.mkdir(exist_ok=True)
    met, preds = evaluar(pmm, indices, args.con_redes)
    met.round(4).to_csv(out / "metricas_pmm.csv", index=False)
    preds.round({"real": 3, "pronostico": 3}).to_csv(out / "predicciones_prueba.csv", index=False)
    print("\nU de Theil por horizonte (prueba):")
    print(met.pivot(index="modelo", columns="h", values="U_Theil").round(2).to_string())
    print("\nMAE ($/kWh):")
    print(met.pivot(index="modelo", columns="h", values="MAE").round(2).to_string())

    pron = pronosticar(pmm, indices, args.con_redes)
    pron.round({"pmm_vl": 3}).to_csv(out / "pronostico_pmm.csv", index=False)
    print("\nPronóstico PMM VL ($/kWh):")
    tabla = pron.pivot(index="mes", columns="modelo", values="pmm_vl")
    print(tabla[tabla.index.month.isin([12, 6])].round(1).to_string())
    graficar(pmm, pron, met, out / "pmm_pronostico.png")
    print(f"\nResultados en {out}")


if __name__ == "__main__":
    main()
