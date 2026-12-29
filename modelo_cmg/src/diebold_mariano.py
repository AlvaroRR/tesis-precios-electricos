r"""
Prueba de Diebold-Mariano y análisis de residuos: ¿Ridge le gana a la persistencia de forma
estadísticamente significativa?

Usa la MISMA validación rodante de validacion_rodante.py (trimestres de prueba desde 2025-01,
ventana de entrenamiento creciente desde 2023-01) pero guarda los errores día a día de Ridge y de
la persistencia, en vez de solo las métricas. Con esos errores calcula:

  1. Prueba de Diebold-Mariano (1995) con pérdida cuadrática y la corrección de muestra pequeña de
     Harvey, Leybourne y Newbold (1997). d_t = e_pers,t² − e_ridge,t²; H0: E[d_t] = 0 (igual
     precisión); H1: E[d_t] > 0 (Ridge más preciso). La varianza de la media de d_t usa las
     autocovarianzas hasta el rezago h−1, porque los errores a h días se traslapan.
     Se reporta por barra (todos los trimestres juntos) y por barra × trimestre.
  2. Residuos de Ridge: sesgo (media), desviación, asimetría, autocorrelación de rezago 1 y 7, y
     prueba de Ljung-Box con 10 rezagos (¿quedó estructura temporal sin explicar?).

Fuente de datos: CMg reales del Coordinador Eléctrico Nacional (datos/cmg_diario.parquet).

Uso:
    py src\diebold_mariano.py                 (h = 1 día)
    py src\diebold_mariano.py --horizonte 7
Salidas en resultados/dm_h{h}/: dm_por_barra.csv, dm_por_pliegue.csv, residuos_ridge.csv,
residuos_ridge.png
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entrenar_cmg import BARRAS_DEFECTO, FUENTE, armar_dataset, columnas, crear_modelos, elegir_barra  # noqa: E402
from validacion_rodante import pliegues  # noqa: E402


def diebold_mariano(e1, e2, h):
    """DM con corrección HLN. e1 = errores del modelo de referencia (persistencia), e2 = del
    modelo evaluado (Ridge). Devuelve (estadístico, valor p unilateral H1: e2 más preciso)."""
    d = np.asarray(e1) ** 2 - np.asarray(e2) ** 2
    n = len(d)
    dm = d - d.mean()
    gamma = [np.sum(dm[k:] * dm[:n - k]) / n for k in range(h)]
    var = (gamma[0] + 2 * sum(gamma[1:])) / n
    if var <= 0:
        return np.nan, np.nan
    estad = d.mean() / np.sqrt(var)
    estad *= np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)      # corrección HLN
    return float(estad), float(1 - stats.t.cdf(estad, df=n - 1))


def ljung_box(x, rezagos=10):
    """Estadístico Q de Ljung-Box y su valor p (chi² con `rezagos` grados de libertad)."""
    x = np.asarray(x) - np.mean(x)
    n = len(x)
    r = [np.sum(x[k:] * x[:n - k]) / np.sum(x * x) for k in range(1, rezagos + 1)]
    q = n * (n + 2) * sum(rk ** 2 / (n - k) for k, rk in enumerate(r, start=1))
    return float(q), float(1 - stats.chi2.cdf(q, rezagos)), r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", default=Path("datos/cmg_diario.parquet"), type=Path)
    ap.add_argument("--barras", nargs="+", default=BARRAS_DEFECTO)
    ap.add_argument("--horizonte", type=int, default=1)
    ap.add_argument("--inicio", default="2023-01-01")
    ap.add_argument("--primera-prueba", default="2025-01-01")
    ap.add_argument("--fin", default="2026-12-01")
    ap.add_argument("--meses", type=int, default=3)
    ap.add_argument("--salida", default=Path("resultados"), type=Path)
    a = ap.parse_args()

    datos = pd.read_parquet(a.datos)
    h, inicio = a.horizonte, pd.Timestamp(a.inicio)
    carpeta = a.salida / f"dm_h{h}"
    carpeta.mkdir(parents=True, exist_ok=True)
    dias = datos.groupby("barra")["fecha"].count()
    barras = [elegir_barra(dias, b) for b in a.barras]

    errores = []
    for barra in barras:
        serie = datos[datos["barra"] == barra].set_index("fecha")["cmg"].sort_index()
        df = armar_dataset(serie, h, None)
        x_tab, _ = columnas(df)
        for desde, hasta in pliegues(a.primera_prueba, a.fin, a.meses):
            ent = df[(df["fecha_obj"] >= inicio) & (df["fecha_obj"] < desde)]
            pru = df[(df["fecha_obj"] >= desde) & (df["fecha_obj"] < hasta)]
            if len(ent) < 200 or len(pru) < 20:
                continue
            ridge = crear_modelos(False)["Ridge"][0]
            ridge.fit(ent[x_tab], ent["objetivo"])
            y = pru["objetivo"].to_numpy()
            errores.append(pd.DataFrame({
                "barra": barra, "pliegue": f"{desde:%Y-%m}", "fecha": pru["fecha_obj"].to_numpy(),
                "e_pers": y - pru["rezago_0"].to_numpy(), "e_ridge": y - ridge.predict(pru[x_tab])}))
    err = pd.concat(errores, ignore_index=True)

    def resumen(g):
        dm, p = diebold_mariano(g.e_pers, g.e_ridge, h)
        return pd.Series({"n": len(g), "RMSE_pers": np.sqrt((g.e_pers ** 2).mean()),
                          "RMSE_ridge": np.sqrt((g.e_ridge ** 2).mean()), "DM": dm, "p_valor": p})

    por_barra = err.groupby("barra").apply(resumen)
    por_pliegue = err.groupby(["barra", "pliegue"]).apply(resumen)
    por_barra.round(4).to_csv(carpeta / "dm_por_barra.csv")
    por_pliegue.round(4).to_csv(carpeta / "dm_por_pliegue.csv")

    filas = []
    for barra, g in err.groupby("barra"):
        r = g.e_ridge.to_numpy()
        q, pq, ac = ljung_box(r)
        filas.append({"barra": barra, "sesgo": r.mean(), "desv": r.std(), "asimetria": stats.skew(r),
                      "ac1": ac[0], "ac7": ac[6] if len(ac) > 6 else np.nan, "LjungBox_Q10": q, "p_LB": pq})
    res = pd.DataFrame(filas).set_index("barra")
    res.round(4).to_csv(carpeta / "residuos_ridge.csv")

    print(f"Diebold-Mariano, h = {h} día(s), Ridge vs persistencia (H1: Ridge más preciso)")
    print(por_barra.round(3).to_string())
    sig = (por_pliegue.p_valor < 0.05).sum()
    print(f"\nPares barra-trimestre con Ridge significativamente mejor (p < 0,05): {sig} de {len(por_pliegue)}")
    print("\nResiduos de Ridge:")
    print(res.round(3).to_string())

    # Figura: histograma y autocorrelación de los residuos de Ridge por barra
    fig, ejes = plt.subplots(2, len(barras), figsize=(3.2 * len(barras), 5.2))
    for j, (barra, g) in enumerate(err.groupby("barra")):
        r = g.e_ridge.to_numpy()
        ejes[0, j].hist(r, bins=40, color="#257de0", alpha=0.85)
        ejes[0, j].set_title(barra.replace("_", " "), fontsize=9)
        ejes[0, j].set_xlabel("residuo [USD/MWh]", fontsize=8)
        _, _, ac = ljung_box(r, 20)
        ejes[1, j].bar(range(1, 21), ac, color="#257de0")
        lim = 1.96 / np.sqrt(len(r))
        ejes[1, j].axhline(lim, color="#c2255c", ls="--", lw=0.8)
        ejes[1, j].axhline(-lim, color="#c2255c", ls="--", lw=0.8)
        ejes[1, j].set_xlabel("rezago [días]", fontsize=8)
        for e in ejes[:, j]:
            e.tick_params(labelsize=7)
            for lado in ("top", "right"):
                e.spines[lado].set_visible(False)
    ejes[0, 0].set_ylabel("frecuencia", fontsize=8)
    ejes[1, 0].set_ylabel("autocorrelación", fontsize=8)
    fig.text(0.01, 0.005, FUENTE, fontsize=6, color="#666")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(carpeta / "residuos_ridge.png", dpi=160)
    print(f"\nResultados en {carpeta}")


if __name__ == "__main__":
    main()
