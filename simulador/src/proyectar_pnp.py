r"""
Proyección del Precio de Nudo Promedio (PNP) para las fijaciones jul-2027, ene-2028 y jul-2028,
aplicando la REGLA DEL DECRETO PNP a los índices proyectados (no un modelo estadístico).

Cómo calcula la CNE el PNP (Modelo PNP light 2027-01, anexos del ITP PNP ene-2027):
  1. Cada contrato de licitación se indexa con su polinomio (hoja "10. Index PNLP"):
         PNELP(t) = Σ_i aporte_i · I_i(t − rezago_i) / I_i(base) · PNELP_base (+ CS en 2023/01 y 2025/01)
         PNPLP(t) = CPI_6m(t − rezago) / CPI_6m(base) · PNPLP_base
     con I_i en promedio móvil (Diesel_3m, GNL_6m, Brent_6m, Carbon_6m, CPI_4m/6m/9m, mes actual incluido).
  2. Cada distribuidora compra a esos precios en su punto de compra (hoja "13. DC") y su PNEP es
         PNEP_dx = Σ compra energía (US$) / Σ despacho (MWh)      (hoja "15. PNP"); igual PNPP.
  3. Se pasa a pesos con el dólar tarifario (916,21 en ene-2027 ≈ dólar observado de agosto 2026,
     cinco meses antes del inicio del período).

Este script repite 1 y 2 con la fecha de indexación de cada fijación futura (abril y octubre, tres
meses antes del período, como "Index PNLP" = oct-2026 para ene-2027) y entrega, por distribuidora,
el factor de cambio del PNEP y del PNPP respecto de ene-2027, más el factor del dólar tarifario.

Supuestos declarados (no hay norma que los fije hacia adelante):
  * Despacho por contrato y punto de compra: el de 1S-2027 (hoja 13. DC). Los futuros ITP traerán el
    despacho de cada semestre.
  * Ajuste/recargo del art. 157 (AR) y costos sistémicos: constantes en US$/MWh.
  * Índices: Brent y CPI = proyecciones oficiales (datos/supuestos_indices_mensual.csv); Diésel y
    Fuel Oil 6 siguen al Brent (método CNE); GNL = Henry Hub (EIA, mismo marcador que la serie CNE);
    Carbón = último valor publicado, porque la proyección CNE (101 US$/t, Res. Ex. 334/2025) usa otro
    marcador que la serie de indexación (141,55 en ago-2026).

Uso:
    py src\proyectar_pnp.py "ruta\Modelo PNP light 2027-01.xlsx"
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos"
sys.path.insert(0, str(RAIZ.parent / "precios_pnp" / "src"))
import indexacion as ix  # noqa: E402  (réplica validada de la hoja 10. Index PNLP)

DOLAR_ENE27 = 916.21
FIJACIONES = {            # período -> (fecha de indexación, mes del dólar tarifario)
    "2027-1": ("2026-10-01", "2026-08"),
    "2027-2": ("2027-04-01", "2027-02"),
    "2028-1": ("2027-10-01", "2027-08"),
    "2028-2": ("2028-04-01", "2028-02"),
}
VENTANAS = {"Diesel_3m": ("Diesel", 3), "GNL_6m": ("GNL", 6), "GNL_4m": ("GNL", 4),
            "Brent_6m": ("Brent", 6), "Carbon_6m": ("Carbon", 6), "CPI_4m": ("CPI", 4),
            "CPI_6m": ("CPI", 6), "CPI_9m": ("CPI", 9)}


def extender_indices(indices):
    """Serie mensual de índices hasta dic-2028: real hasta ago-2026, luego proyecciones oficiales."""
    real = indices.loc[:"2026-08-01", ["Diesel", "Fuel6", "Carbon", "GNL", "Brent", "CPI"]].copy()
    sup = pd.read_csv(DATOS / "supuestos_indices_mensual.csv", dtype={"mes": str})
    sup.index = pd.to_datetime(sup.mes + "-01")
    futuro = pd.DataFrame(index=pd.date_range("2026-09-01", "2028-12-01", freq="MS"))
    futuro["CPI"] = sup.CPI
    futuro["Brent"] = sup.brent
    futuro["GNL"] = sup.henry_hub
    serie = pd.concat([real, futuro])
    serie[["CPI", "Brent", "GNL"]] = serie[["CPI", "Brent", "GNL"]].interpolate()
    ult = real.iloc[-1]
    fut = serie.index > "2026-08-01"
    serie.loc[fut, "Carbon"] = ult.Carbon
    serie.loc[fut, "Diesel"] = ult.Diesel * serie.loc[fut, "Brent"] / ult.Brent
    serie.loc[fut, "Fuel6"] = ult.Fuel6 * serie.loc[fut, "Brent"] / ult.Brent
    for col, (base, k) in VENTANAS.items():
        serie[col] = serie[base].rolling(k).mean()
    return serie


def pnp_por_distribuidora(entradas, dc, indices, fecha_ref, base_idx):
    """PNEP y PNPP (US$) por distribuidora para una fecha de indexación."""
    e = dict(entradas, indices=indices, fecha_ref=pd.Timestamp(fecha_ref))
    idx = ix.indexar_contratos(e).set_index("Contrato")
    fe = idx.PNELP_indexado / base_idx.PNELP_indexado
    fp = idx.PNPLP_indexado / base_idx.PNPLP_indexado
    # contrato de la hoja DC -> contrato de la hoja 10 (mismo prefijo licitación_bloque..._gx)
    clave = dc["Clave10"]
    compra_e = dc["compra_e"] * clave.map(fe).fillna(1.0)
    compra_p = dc["compra_p"] * clave.map(fp).fillna(1.0)
    g = pd.DataFrame({"dx": dc["Dx Despacho"], "desp": dc["desp"], "e": compra_e, "p": compra_p})
    s = g.groupby("dx").sum()
    return pd.DataFrame({"PNEP": s.e / s.desp, "PNPP": s.p / s.desp / 1000})


def clave_hoja10(dc, contratos10):
    """Relaciona cada fila de 13. DC con su contrato de la hoja 10 (licitación, bloque y generador)."""
    nombres = contratos10.Contrato.astype(str)
    def buscar(r):
        lic, bloque, gx = str(r.Licitacion), str(r.Bloque), str(r.Gx)
        cand = nombres[nombres.str.contains(lic, regex=False) & nombres.str.contains(f"_{bloque}", regex=False)
                       & nombres.str.contains(gx[:12], regex=False)]
        return cand.iloc[0] if len(cand) else None
    return dc.apply(buscar, axis=1)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("excel", type=Path)
    args = a.parse_args()
    entradas = ix.leer_entradas(args.excel)
    dc = pd.read_excel(args.excel, "13. DC", header=1)
    dc["desp"] = dc.iloc[:, 30:36].sum(axis=1)
    dc["compra_e"] = dc.iloc[:, 36:42].sum(axis=1)
    dc["compra_p"] = dc.iloc[:, 42:48].sum(axis=1)
    dc["Clave10"] = clave_hoja10(dc, entradas["contratos"])
    sin = dc.Clave10.isna().mean()
    indices = extender_indices(entradas["indices"])
    base_idx = ix.indexar_contratos(dict(entradas, indices=indices)).set_index("Contrato")

    pnp15 = pd.read_excel(args.excel, "15. PNP", header=0).iloc[:, [0, 1, 5, 6]]
    pnp15.columns = ["id_dx", "dx", "PNEP_cne", "PNPP_cne"]
    filas = []
    for sem, (fref, mes_d) in FIJACIONES.items():
        r = pnp_por_distribuidora(entradas, dc, indices, fref, base_idx)
        sup = pd.read_csv(DATOS / "supuestos_indices_mensual.csv", dtype={"mes": str}).set_index("mes")
        dolar = DOLAR_ENE27 if sem == "2027-1" else float(sup.D.get(mes_d, sup.D.iloc[0]))
        for dx, v in r.iterrows():
            filas.append({"semestre": sem, "dx": dx, "PNEP_usd": v.PNEP, "PNPP_usd": v.PNPP, "dolar": dolar})
    t = pd.DataFrame(filas)
    base = t[t.semestre == "2027-1"].set_index("dx")
    t["k_energia"] = t.PNEP_usd / t.dx.map(base.PNEP_usd) * t.dolar / DOLAR_ENE27
    t["k_potencia"] = t.PNPP_usd / t.dx.map(base.PNPP_usd) * t.dolar / DOLAR_ENE27
    t = t.merge(pnp15[["id_dx", "dx"]], on="dx", how="left")

    # validación: ene-2027 reproducido contra la hoja 15 de la CNE
    v = base.join(pnp15.set_index("dx"))
    err = ((v.PNEP_usd - v.PNEP_cne) / v.PNEP_cne).abs()
    print(f"Filas de 13. DC sin contrato en hoja 10 (quedan con factor 1): {sin:.1%}")
    print(f"Validación ene-2027 vs hoja 15 CNE: error máximo PNEP {err.max():.4%} en {err.idxmax()}")
    salida = DATOS / "factores_pnp_proyectados.csv"
    t.round(6).to_csv(salida, index=False)
    print(t[t.dx.isin(["chilquinta", "enel distribución", "cge_z2", "saesa"])].round(3).to_string(index=False))
    print(f"Detalle en {salida}")


if __name__ == "__main__":
    main()
