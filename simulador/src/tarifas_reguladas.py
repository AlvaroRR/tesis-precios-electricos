r"""
Cuenta mensual REGULADA en todas las opciones tarifarias no residenciales (2027-2028), calculada
desde la norma y desde el perfil horario del cliente.

Opciones: BT2, BT3, BT4.3, BT5, AT2, AT3, AT4.3, AT5 (BT4.1/4.2 y AT4.1/4.2 se facturan igual que
4.3 si el cliente contrata exactamente la demanda que usa; BT6/AT6 = BT5/AT5 con otro cargo fijo).

Fuentes
  * Cargos y reglas de facturación: Decreto 5T/2024, numerales 4.4 a 4.10 y 5.4.
  * Fórmulas de precios unitarios: informe técnico del D. 5T/2024 (Res. Ex. CNE 46/2024 rectificada),
    capítulo de fórmulas tarifarias (p. ej. AT4.3: energía = Pe·PEAT; punta = FACP·Pp·PPAT·FNPPA +
    CDAT·FDPPA − CDAT·FDFPA; suministrada = FDFPA·CDAT).
  * Parámetros 2024 por área típica y empresa: mismo informe técnico (CDAT0, CFD0, CFH0, pesos de
    indexación AT, factores de coincidencia, PMPBT, FACD y FACF de cada componente).
  * Horas de punta del SEN: 18:00 a 22:00, lunes a viernes no festivos, abril a septiembre
    (Informe final "Determinación de los períodos de control de punta en el SEN", CNE 2026, sec. 3).
  * FETR no residencial por comuna: decreto 8T/2026 Tabla 18 e ITD PNP ene-2027 (fetr_comuna.csv).

Simplificaciones declaradas
  * Demanda máxima de 15 minutos ≈ demanda máxima horaria del perfil (no hay datos de 15 min).
  * BT2/AT2: potencia contratada = máxima demanda del año (el cliente contrata lo justo).
  * BT5/AT5: potencia de facturación por compra = promedio de las 52 mayores demandas máximas
    diarias en horas de punta de los últimos 12 meses.
  * Los 12 meses previos a ene-2027 se toman como iguales a 2027 (mismas boletas, "año tipo").

Uso:
    py src\tarifas_reguladas.py --familia C1 --empresa CHILQUINTA --comuna Quillota --boletas datos\mis_boletas.csv
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import perfiles as pf     # noqa: E402
import pliego_bt1 as pl   # noqa: E402

IVA = pl.IVA
PUNTA_HORAS = range(18, 22)
PUNTA_MESES = range(4, 10)

# Valores base por área típica (informe técnico D. 5T/2024, cap. 14): CDAT0 $/kW/mes; CFD0 y CFH0 $/mes
CDAT0 = {1: 1718.3, 2: 4942.7, 3: 3981.5, 4: 4014.5, 5: 6936.3, 6: 19369.8,
         7: 2756.3, 8: 31708.7, 9: 7564.8, 10: 21121.3, 11: 21955.8, 12: 46637.6}
CFD0 = {1: 535.3, 2: 1388.0, 3: 759.6, 4: 643.3, 5: 774.7, 6: 817.3,
        7: 1298.8, 8: 3070.0, 9: 6135.9, 10: 2725.9, 11: 2190.2, 12: 3328.6}
CFH0 = dict(CFD0)
# Proporciones de costo AT 2024 (IA1, OA1, AA1, IA2, OA2, AA2), por área típica
PESOS_CDAT = {1: (0.2408, 0.3748, 0.0429, 0.2675, 0.0304, 0.0436),
              3: (0.0989, 0.5063, 0.0169, 0.3086, 0.0227, 0.0466),
              4: (0.1261, 0.4345, 0.0220, 0.3317, 0.0350, 0.0507),
              5: (0.1069, 0.4443, 0.0182, 0.3276, 0.0503, 0.0527)}
# Factor de pérdidas de potencia en horas de máxima utilización BT (PMPBT 2024)
PMPBT = {1: 1.0526, 3: 1.1262, 4: 1.0835, 5: 1.0607}

# Parámetros 2024 por empresa: FACD de CDAT0, FACF de CFD0/CFH0 y factores de coincidencia
# (FNDPB, FDDPB, FNPPB, FDPPB, FDFPB, FNDPA, FDDPA, FNPPA, FDPPA, FDFPA)
EMPRESA_AT = {
    "CHILQUINTA": dict(facd_at=1.011935, facf_d=0.954581, facf_h=0.954581,
                       coin=(0.5839, 0.4272, 0.8561, 0.6515, 0.3739, 0.5031, 0.9676, 0.7451, 0.9672, 0.7450)),
    "ENEL": dict(facd_at=1.042509, facf_d=0.976462, facf_h=0.974865,
                 coin=(0.4733, 0.4410, 0.8412, 0.7550, 0.4900, 0.5049, 0.4901, 0.8408, 0.7644, 0.6370)),
    "CGE": dict(facd_at=1.048223, facf_d=0.964091, facf_h=0.964091,
                coin=(0.5288, 0.5041, 0.6869, 0.7666, 0.4339, 0.6446, 0.6151, 0.7499, 0.8553, 0.5144)),
    "SAESA": dict(facd_at=0.864021, facf_d=0.927972, facf_h=0.927972,
                  coin=(0.4713, 0.4857, 0.8066, 0.7065, 0.3971, 0.5708, 0.8083, 0.7063, 0.9616, 0.5661)),
}
NOMBRES_COIN = ("FNDPB", "FDDPB", "FNPPB", "FDPPB", "FDFPB", "FNDPA", "FDDPA", "FNPPA", "FDPPA", "FDFPA")
OPCIONES = ["BT2", "BT3", "BT4.3", "BT5", "AT2", "AT3", "AT4.3", "AT5"]


def index_cdat(area, ipc, cpi, d, beta):
    ia1, oa1, aa1, ia2, oa2, aa2 = PESOS_CDAT[area]
    return (ia1 * beta + oa1 + aa1) * ipc / pl.IPC0 + (ia2 * beta + oa2 + aa2) * cpi * d / (pl.CPI0 * pl.D0)


def precios_unitarios(empresa, comuna, mes, indices, datos):
    """Precios unitarios SIN IVA de un mes de tarifa (energía $/kWh, potencias $/kW/mes, fijos $/mes)."""
    e, ea = pl.EMPRESAS[empresa], EMPRESA_AT[empresa]
    area = e["area"]
    pr, _, _ = datos["pliego"]
    r = indices.loc[pl.mes_indice(mes)]
    pe3, pp3, _, sem_tx = pl.supuestos_semestre(mes, pr, datos["fetr_res"])
    fetr = datos["fetr_nores"]["2026-2" if mes < "2027-01" else "2027-1"]
    ppat, peat, ppbt, pebt = pl.PERDIDAS[area]
    c = dict(zip(NOMBRES_COIN, ea["coin"]))
    cdat = ((1 + fetr) * datos["fstcd_at"] * e["mod"] * ea["facd_at"]
            * CDAT0[area] * index_cdat(area, r.IPC, r.CPI, r.D, e["beta"]))
    cdbt = ((1 + fetr) * datos["fstcd_bt"] * e["mod"] * e["facd"]
            * pl.CDBT0[area] * pl.index_cdbt(area, r.IPC, r.CPI, r.D, beta=e["beta"]))
    pot_bt = e["facp"] * pp3 * ppat * ppbt                 # compra de potencia llevada a BT
    pot_at = e["facp"] * pp3 * ppat
    sist = pr.loc["2027-1", "sistema_zonal"]
    ipc_f = r.IPC / pl.IPC0
    cdbt_net = cdbt - PMPBT[area] * cdat
    return {
        "ctx": pl.TRANSMISION[sem_tx]["comunes"] + pl.TRANSMISION[sem_tx]["zonal"][sist],
        "e_bt": pe3 * peat * pebt, "e_at": pe3 * peat,
        "cfe": e["facf"] * pl.CFE0[area] * ipc_f,
        "cfd": ea["facf_d"] * CFD0[area] * ipc_f,
        "cfh": ea["facf_h"] * CFH0[area] * ipc_f,
        # BT2 / BT3: presente (PP) y parcialmente presente (PPP) en punta
        "bt_pp": pot_bt * c["FNPPB"] + c["FDPPB"] * cdbt,
        "bt_ppp": pot_bt * c["FNDPB"] + c["FDDPB"] * cdbt,
        "at_pp": pot_at * c["FNPPA"] + cdat * c["FDPPA"],
        "at_ppp": pot_at * c["FNDPA"] + cdat * c["FDDPA"],
        # BT4.3 / AT4.3
        "bt4_sum": c["FDFPB"] * cdbt_net,
        "bt4_punta": pot_bt * c["FNPPB"] + c["FDPPB"] * cdbt - c["FDFPB"] * cdbt_net,
        "at4_sum": c["FDFPA"] * cdat,
        "at4_punta": pot_at * c["FNPPA"] + cdat * c["FDPPA"] - cdat * c["FDFPA"],
        # BT5 / AT5
        "bt5_compra": pot_bt * c["FNPPB"], "at5_compra": pot_at * c["FNPPA"],
        "bt5_punta": cdbt * c["FDPPB"] - cdbt_net * c["FDFPB"],
        "bt5_sum": cdbt_net * c["FDFPB"],
        "at5_punta": cdat * c["FDPPA"] - cdat * c["FDFPA"], "at5_sum": cdat * c["FDFPA"],
        "cdat": cdat, "cdbt": cdbt,
    }


def demandas(perfil):
    """Estadísticos mensuales de demanda (kW) desde el perfil horario (kWh en 1 h = kW medio)."""
    p = perfil.copy()
    p["mes"] = p.fecha_hora.dt.to_period("M")
    hora = p.fecha_hora.dt.hour
    p["punta"] = (p.tipo_dia == "A") & hora.isin(PUNTA_HORAS) & p.fecha_hora.dt.month.isin(PUNTA_MESES)
    g = p.groupby("mes")
    out = pd.DataFrame({"kwh": g.kwh.sum(), "dmax": g.kwh.max()})
    pu = p[p.punta]
    out["dpunta"] = pu.groupby("mes").kwh.max()
    out["dmedia_punta"] = pu.groupby("mes").kwh.mean()
    out["mes_punta"] = out.dpunta.notna()
    diaria = pu.groupby(pu.fecha_hora.dt.date).kwh.max()
    diaria.index = pd.PeriodIndex(pd.to_datetime(diaria.index), freq="M")
    out["top52_punta"] = np.nan
    meses = list(out.index)
    for i, m in enumerate(meses):
        ventana = meses[max(0, i - 11): i + 1]
        d = diaria[diaria.index.isin(ventana)]
        out.loc[m, "top52_punta"] = d.nlargest(52).mean() if len(d) else np.nan
        ult12 = out.loc[ventana]
        out.loc[m, "dsum_2max"] = ult12.dmax.nlargest(2).mean()
        punta12 = ult12[ult12.mes_punta]
        out.loc[m, "dmax_punta12_2max"] = punta12.dmax.nlargest(2).mean() if len(punta12) else 0.0
        # punta facturada en meses sin punta: promedio de las 2 mayores del período de punta anterior
        previas = out.loc[meses[: i + 1]]
        previas = previas[previas.mes_punta]
        out.loc[m, "dpunta_fact"] = (out.loc[m, "dpunta"] if out.loc[m, "mes_punta"]
                                     else previas.dpunta.tail(6).nlargest(2).mean() if len(previas) else 0.0)
    out["contratada"] = out.dmax.rolling(12, min_periods=1).max()
    return out


def facturar(d, u, opcion, cargo3_previo):
    """Monto mensual SIN IVA ni CSP de una opción, con las reglas de facturación del D. 5T/2024."""
    nivel = "bt" if opcion.startswith("BT") else "at"
    energia = d.kwh * (u["e_bt"] if nivel == "bt" else u["e_at"]) + d.kwh * u["ctx"]
    presente = d.dmedia_punta / d.dmax >= 0.5 if d.mes_punta else False
    if opcion.endswith("2"):                          # BT2 / AT2
        precio = u[f"{nivel}_pp"] if presente else u[f"{nivel}_ppp"]
        return u["cfe"] + energia + d.contratada * precio, None
    if opcion.endswith("3"):                          # BT3 / AT3
        precio = u[f"{nivel}_pp"] if presente else u[f"{nivel}_ppp"]
        dem = max(d.dmax, d.dmax_punta12_2max)
        cargo = max(dem * precio, 0.4 * cargo3_previo)
        return u["cfd"] + energia + cargo, cargo
    if opcion.endswith("4.3"):
        return (u["cfh"] + energia + d.dpunta_fact * u[f"{nivel}4_punta"]
                + d.dsum_2max * u[f"{nivel}4_sum"]), None
    if opcion.endswith("5"):
        return (u["cfh"] + energia + d.top52_punta * u[f"{nivel}5_compra"]
                + d.dpunta_fact * u[f"{nivel}5_punta"] + d.dsum_2max * u[f"{nivel}5_sum"]), None
    raise ValueError(opcion)


def datos_tarifa(empresa, comuna, sistema=None):
    """Datos de la comuna para todas las opciones tarifarias (mismos filtros que pl.datos_comuna)."""
    e = pl.EMPRESAS[empresa]
    pr, fstcd_bt, fetr_res = pl.datos_comuna(empresa, comuna, sistema)
    clave = comuna.casefold()
    fs = pd.read_csv(pl.DATOS / "fstcd_comuna.csv")
    fs = fs[(fs.id_dx == e["id"]) & (fs.empresa == empresa) & (fs.comuna.str.casefold() == clave)]
    fe = pd.read_csv(pl.DATOS / "fetr_comuna.csv")
    fe = fe[(fe.id_dx == e["id"]) & (fe.distribuidora == empresa) & (fe.comuna.str.casefold() == clave)]
    sist = pr.loc[pr.index.max(), "sistema_zonal"]
    fe = fe[fe.sistema_zonal.str.endswith(sist)] if (fe.sistema_zonal.str.endswith(sist)).any() else fe
    fe = fe.drop_duplicates("semestre").set_index("semestre")
    return {"pliego": (pr, fstcd_bt, fetr_res), "fetr_res": fetr_res, "fetr_nores": fe.fetr_nores,
            "fstcd_bt": fstcd_bt, "fstcd_at": float(fs.fstcd_cdat.iloc[0])}


def cuentas_reguladas(perfil, empresa, comuna, opciones=OPCIONES, desde="2027-01"):
    """Tabla mes x opción con la cuenta regulada ($ con IVA). perfil debe incluir 12 meses previos."""
    ind = pl.tabla_indices()
    datos = datos_tarifa(empresa, comuna)
    dem = demandas(perfil)
    filas = []
    cargo3 = {o: 0.0 for o in opciones}
    hist3 = {o: [] for o in opciones}
    for m, d in dem.iterrows():
        mes = str(m)
        if mes < "2026-01":
            continue
        u = precios_unitarios(empresa, comuna, max(mes, "2026-12"), ind, datos)
        fila = {"mes": mes, "kwh": d.kwh, "dmax_kw": d.dmax, "dpunta_kw": d.dpunta}
        for o in opciones:
            neto, c3 = facturar(d, u, o, max(hist3[o][-11:], default=0.0))
            if c3 is not None:
                hist3[o].append(c3)
            fila[o] = neto * (1 + IVA) + d.kwh * pl.cargo_servicio_publico(d.kwh, mes)
        filas.append(fila)
    t = pd.DataFrame(filas).set_index("mes")
    return t[t.index >= desde]


def peaje_distribucion(perfil, empresa, comuna, nivel="AT", desde="2027-01", r_mpc=1):
    """Peaje de distribución mensual ($ con IVA) de un cliente LIBRE conectado a la red de la distribuidora.

    Fórmulas del informe técnico "Fijación de Peajes de Distribución" (Res. Ex. CNE 556/2025, ITD;
    preliminar Res. Ex. 381/2025), cap. IV, peajes DX-AT y DX-BT:
      cargo fijo              CFHS
      energía                 (PEAT−1)·Pe_s/e + PEAT·(Pe − Pe_s/e) + PEAT·CMPC·r      [BT: PEBT·PEAT]
      compras de potencia     FACP·FNPPA·(PPAT−1)·Pp_s/e + FACP·FNPPA·PPAT·(Pp − Pp_s/e)
                              sobre el promedio de las 52 mayores demandas de punta (12 meses)
      suministrada (distrib.) FDFPA·CDAT                       [BT: FDFPB·(CDBT − PMPBT·CDAT)]
      punta (distrib.)        FDPPA·CDAT − FDFPA·CDAT          [BT: FDPPB·CDBT − FDFPB·(CDBT − PMPBT·CDAT)]
    r = 1 para un cliente que migra a libre entre el 02-08-2022 y el 31-12-2035 (paga el cargo MPC
    vía peaje hasta 2035, Ley 21.472 art. 15); r = 0 para libres antiguos.

    Pe − Pe_s/e = 0 y Pp − Pp_s/e = 0 por norma: el listado de precios por subestación primaria
    (Res. Ex. CNE 449/2026, art. 1°) asigna a cada subestación el Pe y Pp del par empresa–sistema
    zonal (D. 8T/2026, Tabla 11; Chilquinta STx C: 100,192 $/kWh y 10.984,93 $/kW/mes) y ordena sumarle
    los cargos o descuentos de la comuna (art. 157 LGSE, 7° trans. Ley 21.667), que es exactamente
    Pe** de la comuna (Quillota: 100,192 − 23,796 + 0,562 = 76,958). Quedan las pérdidas y el MPC.
    """
    ind = pl.tabla_indices()
    datos = datos_tarifa(empresa, comuna)
    pr = datos["pliego"][0]
    e, ea = pl.EMPRESAS[empresa], EMPRESA_AT[empresa]
    ppat, peat, ppbt, pebt = pl.PERDIDAS[e["area"]]
    c = dict(zip(NOMBRES_COIN, ea["coin"]))
    dem = demandas(perfil)
    n = nivel.lower()
    filas = []
    for m, d in dem.iterrows():
        mes = str(m)
        if mes < desde:
            continue
        u = precios_unitarios(empresa, comuna, mes, ind, datos)
        sem = "2026-2" if mes < "2027-01" else "2027-1"
        pe, pp = pl.precio_sin_mpc(mes, pr)                     # sin MPC
        mpc = pr.loc["2026-2", "Pe3"] - pr.loc["2026-2", "Pe2"] if mes < "2027-01" else pl.cargos_mpc(mes)[0]
        fe = peat * (pebt if n == "bt" else 1.0)
        fp = ppat * (ppbt if n == "bt" else 1.0)
        fnpp = c["FNPPB"] if n == "bt" else c["FNPPA"]
        energia = d.kwh * ((fe - 1) * pe + fe * mpc * r_mpc)
        potencia = d.top52_punta * e["facp"] * fnpp * (fp - 1) * pp
        distrib = u["cfh"] + d.dpunta_fact * u[f"{n}5_punta"] + d.dsum_2max * u[f"{n}5_sum"]
        filas.append({"mes": mes, "peaje_energia": energia * (1 + IVA),
                      "peaje_potencia": potencia * (1 + IVA), "peaje_vad": distrib * (1 + IVA)})
    t = pd.DataFrame(filas).set_index("mes")
    t["peaje_distribucion"] = t.sum(axis=1)
    return t


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--boletas", default=str(pf.DATOS / "mis_boletas.csv"))
    a.add_argument("--familia", choices=list(pf.FAMILIAS), default="C1")
    a.add_argument("--empresa", choices=list(pl.EMPRESAS), required=True)
    a.add_argument("--comuna", required=True)
    args = a.parse_args()
    kwh = pf.leer_boletas(args.boletas)
    perfil = pd.concat([pf.perfil_horario(kwh, args.familia, y) for y in (2026, 2027, 2028)])
    t = cuentas_reguladas(perfil, args.empresa, args.comuna)
    salida = pf.DATOS / f"cuentas_reguladas_{args.familia}_{args.empresa}_{args.comuna}.csv"
    t.round(0).to_csv(salida)
    print(f"Familia {args.familia}, {args.empresa}/{args.comuna} ($ con IVA)")
    print(t.round(0).to_string())
    tot = t.groupby(t.index.str[:4])[OPCIONES].sum()
    print("\nTotal anual por opción:")
    print(tot.round(0).to_string())
    print(f"\nOpción más barata 2027: {tot.loc['2027'].idxmin()}")
    print(f"Detalle en {salida}")


if __name__ == "__main__":
    main()
