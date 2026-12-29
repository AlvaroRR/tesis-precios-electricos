r"""
Exporta los precios del simulador a web/datos.json para la plataforma web.

La página reparte el consumo en horas y factura en el navegador; aquí solo se precalculan los
precios unitarios de cada empresa, comuna y mes (2027-01 a 2028-12), con las mismas funciones que
usa el simulador en Python (pliego_bt1, tarifas_reguladas, precio_libre). Así la web y el código
de la tesis dan el mismo resultado.

Uso:
    py src\exportar_web.py
"""
import json
from pathlib import Path

import holidays
import pandas as pd

import pliego_bt1 as pl
import perfiles as pf
import precio_libre as lb
import tarifas_reguladas as tr

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "web" / "datos.json"
MESES = [str(m) for m in pd.period_range("2026-12", "2028-12", freq="M")]   # dic-2026: historia de BT3/AT3
CLAVES_U = ["ctx", "e_bt", "e_at", "cfe", "cfd", "cfh", "bt_pp", "bt_ppp", "at_pp", "at_ppp",
            "bt4_sum", "bt4_punta", "at4_sum", "at4_punta", "bt5_compra", "at5_compra",
            "bt5_punta", "bt5_sum", "at5_punta", "at5_sum"]
CLAVES_BT1 = ["cargo_fijo", "distribucion", "energia", "compras_potencia", "transmision"]


def r(x, n=4):
    return round(float(x), n)


def comunas_validas(empresa):
    e = pl.EMPRESAS[empresa]
    fs = pd.read_csv(pl.DATOS / "fstcd_comuna.csv")
    return sorted(set(fs[(fs.id_dx == e["id"]) & (fs.empresa == empresa)].comuna))


def exportar_comuna(emp, com, datos, ind):
    """Precios unitarios de los 24 meses de una comuna (None si falta 1S-2027)."""
    pr = datos["pliego"][0]
    if "2027-1" not in pr.index or "2027-1" not in datos["fetr_res"].index:
        return None
    filas = []
    for m in MESES:
        if m < "2027-01" and ("2026-2" not in pr.index or "2026-2" not in datos["fetr_res"].index):
            m = "2027-01"                 # sin precio 2S-2026 en este sistema: se usa ene-2027
        b = pl.pliego_mes(emp, com, m, ind, datos["pliego"])
        u = tr.precios_unitarios(emp, com, m, ind, datos)
        pe, pp = pl.precio_sin_mpc(m, pr)
        filas.append([r(b[k]) for k in CLAVES_BT1] + [r(u[k]) for k in CLAVES_U] + [r(pe), r(pp, 2)])
    return {"sist": str(pr.loc["2027-1", "sistema_zonal"]), "m": filas}


def main():
    ind = pl.tabla_indices()
    ipc = pd.read_csv(pl.DATOS / "supuestos_indices_mensual.csv", dtype={"mes": str}).set_index("mes").IPC
    modelos = ["Hibrido", "Persistencia", "Ridge", "LSTM", "GRU", "CNN"]
    pmm = {}
    for mo in modelos:
        serie = lb.pmm_pronosticado(mo, ipc)
        pmm[mo] = [r(serie.get(x, serie.iloc[0]), 3) for x in MESES]

    formas = {}
    for fam in ("R", "C1", "I1"):
        s, w_b = pf.formas_familia(fam)
        formas[fam] = {"A": [r(v, 6) for v in s.A], "B": [r(v, 6) for v in s.B], "wB": r(w_b, 4)}

    feriados = sorted(str(d) for y in (2026, 2027, 2028) for d in holidays.Chile(years=y))
    tx = {}
    for sem, t in pl.TRANSMISION.items():
        zt = pl.ZONAL_TENSION.get(sem, pl.ZONAL_TENSION_2027_1)
        tx[sem] = {"comunes": r(t["comunes"]), "dedicado": r(t["dedicado"]),
                   "zonal": {k: r(v) for k, v in t["zonal"].items()},
                   "zonal_kv": {s: {str(kv): r(v) for kv, v in d.items()} for s, d in zt.items()}}

    meta = {
        "meses": MESES, "iva": pl.IVA, "csp_base": pl.CSP_BASE,
        "fet_tramos": [[(None if l == float("inf") else l), f] for l, f in pl.FET_TRAMOS],
        "csp_factor": [r(1.0 if m < "2028-01" else ind.IPC["2027-10"] / 151.47, 5) for m in MESES],
        "mpc": [r(pl.cargos_mpc(m)[0]) for m in MESES], "nt": [r(pl.cargos_mpc(m)[1]) for m in MESES],
        "sem_tx": [pl.semestre(m) if pl.semestre(m) in pl.TRANSMISION else "2027-1" for m in MESES],
        "punta_horas": list(tr.PUNTA_HORAS), "punta_meses": list(tr.PUNTA_MESES),
        "formas": formas, "feriados": feriados, "pmm": pmm, "tx": tx,
    }

    empresas = {}
    for emp in pl.EMPRESAS:
        e, ea = pl.EMPRESAS[emp], tr.EMPRESA_AT[emp]
        ppat, peat, ppbt, pebt = pl.PERDIDAS[e["area"]]
        c = dict(zip(tr.NOMBRES_COIN, ea["coin"]))
        comunas = {}
        for com in comunas_validas(emp):
            try:
                pares = [(com, None, tr.datos_tarifa(emp, com))]
            except ValueError as err:
                if "más de un sistema" not in str(err):
                    print("omitida", emp, com, err)
                    continue
                # comuna repartida entre dos sistemas zonales: una entrada por sistema
                sistemas = sorted(set(pd.read_csv(pl.DATOS / "precios_traspasables_comuna.csv")
                                      .query("id_dx == @e['id']").pipe(lambda d: d[d.comuna.astype(str).str.casefold() == com.casefold()]).sistema_zonal))
                pares = [(f"{com} (sistema zonal {s})", s, tr.datos_tarifa(emp, com, s)) for s in sistemas]
            for nombre, sist_sel, datos in pares:
                comunas[nombre] = exportar_comuna(emp, com, datos, ind)
                if comunas[nombre] is None:
                    del comunas[nombre]
                    print("omitida", emp, nombre, "sin datos 1S-2027")
        empresas[emp] = {"perdidas": [ppat, peat, ppbt, pebt], "facp": e["facp"],
                         "fnppa": c["FNPPA"], "fnppb": c["FNPPB"], "comunas": comunas}
        print(emp, len(comunas), "comunas")

    SALIDA.parent.mkdir(exist_ok=True)
    out = {"meta": meta, "claves": CLAVES_BT1 + CLAVES_U + ["pe_sin_mpc", "pp_sin_mpc"], "empresas": empresas}
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("Escrito", SALIDA, f"{SALIDA.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
