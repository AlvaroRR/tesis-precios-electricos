"""
Proyección de los cargos únicos de transmisión 2S-2027, 1S-2028 y 2S-2028 con la regla de la norma.

Fuente: planilla de cálculo definitivo de la CNE del primer semestre 2027 (anexos del ITD aprobado
por la Res. Ex. CNE N° 719/2026, carpeta "00_Publico"):
  - Anexo N°4/CargoTransmisión1Sem2027_ITD.xlsx: hojas CTx, DemandaTotal, Pagos y Exenciones 2027.
  - Anexo N°3/02_VATT/VATT Zonal 2020-2023_ITD_Sep26.xlsx: coeficientes de indexación (D. 7T/2022)
    y valorización por tramo, para los pesos IPC/CPI de cada sistema (se calculan una vez con --pesos).
  - VATT Nacional 2020-2023_ITD_Sep26.xlsm, hoja "Coef. de Indexación" (Tabla 46 del D. 7T/2022).

Regla de cálculo (D. 10/2019, arts. 115-117 LGSE, como en la hoja CTx de la CNE):
  cargo por nivel  = (VATT_anual / 2 - IT_semestral) / energía aguas abajo del nivel   [$/kWh]
  cargo acumulado  = suma de los niveles desde 220 kV hasta el nivel del cliente
  cargo final      = cargo acumulado + saldos acumulados / energía aguas abajo
  cargos 25T, CNI y retiro = (pagos semestrales - IT + saldos) / energía
  SSCC             = VA_anual / 2 / energía + saldo / energía

Cómo se proyecta cada término (de dónde sale):
  - VATT en US$: fórmula de indexación del D. 7T/2022,
        índice = alfa·(IPC/IPC0)·(D0/D) + beta·(CPI/CPI0)   (AVI; gama/delta para COMA y AEIR),
    con IPC, CPI y dólar proyectados (supuestos_indices_mensual.csv) y el mismo desfase de la CNE
    (VATT indexado al mes de corte, índices de 2 meses antes).
  - VATT en $: dólar promedio de los 6 meses que terminan 3 meses antes del semestre (la CNE usó
    abr-sep 2026 = 916,21 para 1S-2027).
  - Energía 2S-2027: previsión mensual de la Res. Ex. CNE 102/2026 (hoja DemandaTotal, jul-dic).
  - Pagos y exenciones art. 25 transitorio 2S-2027: misma hoja de la CNE, meses jul-dic 2027.
  - Saldos: la CNE los reparte en cuotas (CTx, celdas "Cantidad Semestres"): nacional y zonales
    A, C, E, F en 2 semestres -> la segunda cuota va en 2S-2027; B, D y dedicado en 1 semestre.

Supuestos declarados (ninguna norma los fija por adelantado):
  - Ingresos tarifarios (IT): mantienen su proporción sobre el VATT de 1S-2027 (los informa el CEN
    con datos del semestre anterior).
  - 2028: la previsión de demanda de la Res. 102/2026 solo cubre 2027, así que se usa la energía del
    mismo semestre de 2027; pagos 25T iguales a los del mismo semestre de 2027; saldos nuevos = 0
    (se conocen solo cuando el CEN cierra cada semestre).
  - Las energías de los cargos CNI y retiro (subconjuntos de la demanda) se escalan con la energía
    total del semestre.

Uso:
  py src\\proyectar_transmision.py "<ruta a CargoTransmisión1Sem2027_ITD.xlsx>"
  py src\\proyectar_transmision.py "<ruta CTx>" --pesos "<ruta a VATT Zonal 2020-2023_ITD_Sep26.xlsx>"
Salida: datos/cargos_transmision_proyectados.csv (lo lee pliego_bt1.py).
"""
import argparse
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos"

SISTEMAS = ["A", "B", "C", "D", "E", "F"]
NIVELES = ["220", "154", "110", "66", "44", "33", "Tx < 25"]   # orden de la cascada (aguas abajo)

# Semestres: mes de indexación del VATT y meses del dólar promedio (regla CNE 1S-2027: sep-26 y abr-sep 26)
SEMESTRES = {
    "2027-1": {"idx": "2026-09", "dolar": ("2026-04", "2026-09")},
    "2027-2": {"idx": "2027-03", "dolar": ("2026-10", "2027-03")},
    "2028-1": {"idx": "2027-09", "dolar": ("2027-04", "2027-09")},
    "2028-2": {"idx": "2028-03", "dolar": ("2027-10", "2028-03")},
}
# Índices reales jul-2026 a oct-2026 (hoja Indexación del anexo VATT Zonal; IPC sep-26 del ITD PNP ene-2027;
# oct-26 = índices de la Res. Ex. CNE 737/2026). El CPI de sep-26 no se usa.
INDICES_REALES = pd.DataFrame(
    {"IPC": [149.24, 150.17, 150.76, 151.47], "CPI": [333.918, 334.98, None, 337.511],
     "D": [930.97, 917.66, 947.27, 982.28]},
    index=["2026-07", "2026-08", "2026-09", "2026-10"])
DOLAR_1S2027 = 916.2134            # dólar promedio abr-sep 2026 usado por la CNE (hoja VATT_Zonal_Dedicado)
# Coeficientes nacionales (D. 7T/2022, Tabla 46): alfa, beta, gama, delta; ponderación por tipo
COEF_NACIONAL = {"Línea": (0.52, 0.48, 0.36, 0.64), "Subestación": (0.35, 0.65, 0.462, 0.538),
                 "Transformación": (0.09, 0.91, 0.09, 0.91)}
# Peso IPC del VATT nacional: Tabla 46 ponderada por AVI y COMA+AEIR de cada tramo
# (VATT Nacional 2020-2023_ITD_Sep26.xlsm, hoja DatosIndex). Calculado una vez: 0,447.
PESO_IPC_NACIONAL = 0.447
# Cuotas de saldos (hoja CTx de la CNE): semestres en que se reparte el saldo a sep-2026
CUOTAS_SALDO = {"nacional": 2, "A": 2, "C": 2, "E": 2, "F": 2, "B": 1, "D": 1, "dedicado": 1}


def mes_menos(mes, n):
    return str(pd.Period(mes, "M") - n)


def indices():
    """Serie mensual de IPC, CPI y dólar: reales hasta oct-2026 y supuestos oficiales después."""
    s = pd.read_csv(DATOS / "supuestos_indices_mensual.csv", dtype={"mes": str}).set_index("mes")
    return pd.concat([INDICES_REALES, s.loc[s.index > "2026-10", ["IPC", "CPI", "D"]]])


def leer_ctx(ruta):
    """Lee los cuadros de la hoja CTx de la planilla CNE 1S-2027."""
    c = pd.read_excel(ruta, "CTx", header=None)
    z = c.iloc[7:49, :13].copy()
    z.columns = ["sistema", "nivel", "vatt", "it", "energia", "energia_ab", "c_nivel", "c_acum",
                 "saldo", "saldo_rev", "s_kwh", "s_acum", "final"]
    z["sistema"] = z.sistema.str[-1]
    z["nivel"] = z.nivel.astype(str)
    z = z.set_index(["sistema", "nivel"]).astype(float)
    fila = lambda r, n: c.iloc[r, 1:n].astype(float).tolist()
    ded = dict(zip(["vatt", "it", "energia", "c", "saldo", "rev", "s", "final"], fila(56, 9)))
    nac = dict(zip(["vatt", "it", "energia", "c", "saldo", "rev", "s", "final"], fila(63, 9)))
    t25 = {k: dict(zip(["pagos", "it", "saldo", "rev", "energia", "final"], fila(r, 7)))
           for k, r in [("exenciones", 69), ("cni", 75), ("retiro", 81)]}
    ss = dict(zip(["va", "energia", "c", "saldo", "s", "final"], fila(87, 7)))
    return z, ded, nac, t25, ss


def energia_semestral(ruta):
    """Energía 2027 por semestre, sistema y nivel (previsión Res. Ex. CNE 102/2026)."""
    d = pd.read_excel(ruta, "DemandaTotal").iloc[:, :5]
    d.columns = ["origen", "mes", "sistema", "nivel", "mwh"]
    d = d.dropna(subset=["mes"])
    d["sem"] = pd.to_datetime(d.mes).dt.month.le(6).map({True: 1, False: 2})
    d["nivel"] = d.nivel.astype(str)
    zon = d[d.sistema.str.startswith("Sistema")].assign(sistema=lambda t: t.sistema.str[-1])
    return {
        "zonal": zon.groupby(["sem", "sistema", "nivel"]).mwh.sum(),
        "total": d.groupby("sem").mwh.sum(),
        "regulado": d[d.origen == "ClienteRegulado"].groupby("sem").mwh.sum(),
    }


def pagos_25t(ruta):
    p = pd.read_excel(ruta, "Pagos y Exenciones 2027")
    p["sem"] = pd.to_datetime(p.Atributo).dt.month.le(6).map({True: 1, False: 2})
    g = p.groupby(["ITEM", "sem"]).Valor.sum()
    return {s: {"exenciones": g["Exención CET", s] + g["Otras Exenciones", s],
                "cni": g["Exención a CNI", s], "retiro": g["Peaje Ret CNI", s]} for s in (1, 2)}


def _num(v):
    """Convierte una celda a número (celdas vacías o con texto valen 0)."""
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def pesos_desde_anexo(ruta_vatt_zonal):
    """Peso IPC de la fórmula de indexación por sistema y nivel (el resto es CPI). Se guarda en CSV."""
    import openpyxl
    wb = openpyxl.load_workbook(ruta_vatt_zonal, read_only=True, data_only=True)
    coef = {}
    for r in wb["Indexación"].iter_rows(min_row=5, max_row=26, max_col=9, values_only=True):
        if r[3]:
            coef[(r[3], r[4])] = r[5:9]
    ws = wb["Valorización 2020-2023"]
    filas = []
    for i, r in enumerate(ws.iter_rows(values_only=True)):
        if i == 3:
            j_sep = [j for j, v in enumerate(r) if str(v).startswith("2026-09")][0]
        if i < 4 or r[1] is None:
            continue
        zona = r[2] if str(r[1]).lower() == "zonal" else "Dedicado"
        tipo = "Tramos" if r[3] == "Tramo" else r[3]
        al, be, ga, de = coef[(zona, tipo)]
        avi, otros = _num(r[10]), _num(r[11]) + _num(r[12])
        frac_ipc = (avi * al + otros * ga) / (avi + otros) if avi + otros else 0
        filas.append((zona[-1] if zona != "Dedicado" else "Ded", str(r[8]), frac_ipc, _num(r[j_sep])))
    d = pd.DataFrame(filas, columns=["sistema", "nivel", "frac_ipc", "vatt_sep26"])
    d["x"] = d.frac_ipc * d.vatt_sep26
    g = d.groupby(["sistema", "nivel"])[["x", "vatt_sep26"]].sum()
    g["peso_ipc"] = g.x / g.vatt_sep26
    g = g[["peso_ipc"]].reset_index()
    g.to_csv(DATOS / "pesos_indexacion_vatt.csv", index=False)
    return g


def factor_vatt(peso_ipc, idx, sem):
    """Factor del VATT en $ respecto de 1S-2027, por indexación (US$) y dólar promedio."""
    if sem == "2027-1":
        return 1.0                                      # semestre base: valores de la CNE
    m1 = mes_menos(SEMESTRES["2027-1"]["idx"], 2)       # índices con 2 meses de desfase
    m2 = mes_menos(SEMESTRES[sem]["idx"], 2)
    r_ipc = idx.IPC[m2] / idx.IPC[m1] * idx.D[m1] / idx.D[m2]   # parte IPC de la fórmula, en US$
    r_cpi = idx.CPI[m2] / idx.CPI[m1]
    usd = peso_ipc * r_ipc + (1 - peso_ipc) * r_cpi
    a, b = SEMESTRES[sem]["dolar"]
    dolar = idx.D.loc[a:b].mean()
    return usd * dolar / DOLAR_1S2027


def proyectar(ruta):
    z, ded, nac, t25, ss = leer_ctx(ruta)
    en = energia_semestral(ruta)
    pag = pagos_25t(ruta)
    idx = indices()
    pesos = pd.read_csv(DATOS / "pesos_indexacion_vatt.csv", dtype={"nivel": str}).set_index(["sistema", "nivel"]).peso_ipc
    peso_nac = PESO_IPC_NACIONAL
    filas = []
    for sem in SEMESTRES:
        s_dem = int(sem[-1])                          # semestre de demanda 2027 que se usa
        n_cuota = 1 if sem == "2027-1" else (2 if sem == "2027-2" else 3)
        e_tot = en["total"][s_dem]
        e_tot_1 = en["total"][1]
        # --- zonal por sistema y nivel (cascada aguas abajo) ---
        for s in SISTEMAS:
            acum, s_acum = 0.0, 0.0
            for k, niv in enumerate(NIVELES):
                fila = z.loc[(s, niv)]
                e_ab = sum(en["zonal"].get((s_dem, s, n), 0.0) for n in NIVELES[k:])
                p = pesos.get((s, niv), pesos.get((s, "Tx < 25"), 0.8))
                f = factor_vatt(p, idx, sem)
                vatt = fila.vatt * f
                it = fila.it * f                                       # IT: misma proporción del VATT
                acum += (vatt / 2 - it) / e_ab / 1000 if e_ab and fila.vatt else 0.0
                saldo = fila.saldo if n_cuota <= CUOTAS_SALDO[s] else 0.0
                s_acum += saldo / e_ab / 1000 if e_ab else 0.0
                filas.append((sem, "zonal", s, niv, acum + s_acum))
        # --- dedicado, nacional, 25T y SSCC ---
        f_ded = factor_vatt(pesos.get(("Ded", "Tx < 25"), 0.75), idx, sem)
        e_reg = en["regulado"][s_dem]
        c_ded = (ded["vatt"] / 2 - ded["it"]) * f_ded / e_reg / 1000
        c_ded += (ded["saldo"] if n_cuota <= CUOTAS_SALDO["dedicado"] else 0) / e_reg / 1000
        f_nac = factor_vatt(peso_nac, idx, sem)
        c_nac = (nac["vatt"] / 2 - nac["it"]) * f_nac / e_tot / 1000
        c_nac += (nac["saldo"] if n_cuota <= CUOTAS_SALDO["nacional"] else 0) / e_tot / 1000
        comp = {"dedicado": c_ded, "nacional": c_nac}
        for k, v in t25.items():
            e_k = v["energia"] * e_tot / e_tot_1
            saldo = v["saldo"] if n_cuota <= CUOTAS_SALDO["nacional"] else 0.0
            comp[k] = (pag[s_dem][k] - v["it"] + saldo) / e_k / 1000
        ipc_r = idx.IPC[mes_menos(SEMESTRES[sem]["idx"], 2)] / idx.IPC[mes_menos("2026-09", 2)]
        comp["sscc"] = ss["va"] * ipc_r / 2 / e_tot / 1000 + (ss["saldo"] if n_cuota == 1 else 0) / e_tot / 1000
        for k, v in comp.items():
            filas.append((sem, k, "", "", v))
    out = pd.DataFrame(filas, columns=["semestre", "componente", "sistema", "nivel", "cargo_kwh"])
    return out, z, ded, nac, t25, ss


def validar(out, z, ded, nac, t25, ss):
    """Compara 1S-2027 recalculado contra los cargos publicados (Res. Ex. CNE 719/2026)."""
    o = out[out.semestre == "2027-1"]
    zon = o[o.componente == "zonal"].set_index(["sistema", "nivel"]).cargo_kwh
    err_z = (zon - z["final"].reindex(zon.index)).abs().max()
    ref = {"dedicado": ded["final"], "nacional": nac["final"], "exenciones": t25["exenciones"]["final"],
           "cni": t25["cni"]["final"], "retiro": t25["retiro"]["final"], "sscc": ss["final"]}
    otros = o[o.componente != "zonal"].set_index("componente").cargo_kwh
    err_o = max(abs(otros[k] - v) for k, v in ref.items())
    print(f"Validación 1S-2027 vs CNE: error máximo zonal {err_z:.4f} $/kWh, otros {err_o:.4f} $/kWh")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ctx", help="ruta a CargoTransmisión1Sem2027_ITD.xlsx (Anexo N°4)")
    ap.add_argument("--pesos", help="ruta a VATT Zonal 2020-2023_ITD_Sep26.xlsx para recalcular pesos")
    a = ap.parse_args()
    if a.pesos:
        print(pesos_desde_anexo(a.pesos))
    out, *ref = proyectar(a.ctx)
    validar(out, *ref)
    out.to_csv(DATOS / "cargos_transmision_proyectados.csv", index=False)
    piv = out[out.nivel.isin(["Tx < 25", ""])].assign(
        clave=lambda t: t.componente.where(t.componente != "zonal", "zonal " + t.sistema))
    print(piv.pivot_table(index="clave", columns="semestre", values="cargo_kwh").round(3).to_string())
    print(f"Detalle en {DATOS / 'cargos_transmision_proyectados.csv'}")


if __name__ == "__main__":
    main()
