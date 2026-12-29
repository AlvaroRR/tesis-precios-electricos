r"""
Cálculo del pliego BT1a (red aérea) de una distribuidora y comuna, mes a mes, SOLO desde la norma.

Cada línea del pliego sale de un documento público; no se necesita el pliego de la empresa.

  Línea del pliego ($/kWh o $/mes, con IVA)   Fórmula                                         Fuente
  -----------------------------------------   ---------------------------------------------   -------------------------------
  Cargo fijo mensual                          FACF · CFE0[área] · IPC/IPC0                    D. 5T/2024 num. 7.4, 7.8 e, 7.9
  Distribución (potencia base)                (1+FETR) · FSTCD · MOD · FACD                   D. 5T/2024 num. 7.3, 7.7, 7.8 b,
                                                · Index(CDBT0[área]) / NHUDB                    7.9, 7.11; FETR: decreto PNP
  Energía                                     Pe*** · PEAT · PEBT                             decreto PNP (Pe*** incluye MPC);
                                                                                              pérdidas D. 5T/2024 num. 7.6
  Compras de potencia                         FACP · Pp*** · PPAT · PPBT / NHUNB              decreto PNP; D. 5T/2024 7.5, 7.10
  Transmisión                                 cargos comunes + zonal (Tx < 25 kV)             Res. Ex. CNE semestral
  Servicio público + FET (sin IVA)            0,911 + FET del tramo de consumo                Res. Ex. CNE 662/2026

Los índices (IPC, CPI, dólar) de un mes de tarifa son los del SEGUNDO mes anterior (D. 5T/2024, 7.8 a).
Todos los parámetros del Decreto 5T/2024 se tomaron del informe técnico rectificado
(Res. Ex. CNE 46/2024 y su rectificación, mayo 2024), valores del año 2024.

Uso:
    py src\pliego_bt1.py --validar                        (contra el pliego real Chilquinta dic-2026)
    py src\pliego_bt1.py                                  (4 empresas, comuna principal, 180 kWh)
    py src\pliego_bt1.py --empresa ENEL --comuna Maipú --kwh 250
"""
import argparse
from pathlib import Path

import pandas as pd

IVA = 0.19
HASTA = "2028-12"   # último mes de tarifa a proyectar (horizonte de 2 años)
RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos"

# Valores base de octubre 2019 (D. 5T/2024, numeral 7.8 a)
IPC0, CPI0, D0 = 103.470, 257.346, 721.030

# Valores base por área típica (D. 5T/2024): CDBT0 en $/kW/mes (7.3) y CFE0 en $/cliente/mes (7.4)
CDBT0 = {1: 6201.5, 2: 13920.0, 3: 11803.6, 4: 10617.4, 5: 16827.1, 6: 34464.0,
         7: 10794.5, 8: 53768.5, 9: 24845.9, 10: 43330.9, 11: 36015.6, 12: 83474.6}
CFE0 = {1: 435.6, 2: 1388.0, 3: 759.6, 4: 643.3, 5: 774.7, 6: 817.3,
        7: 1197.4, 8: 3070.0, 9: 3063.0, 10: 2314.7, 11: 1714.3, 12: 3328.6}

# Factores de pérdidas 2024 por área típica (D. 5T/2024, 7.6): PPAT, PEAT, PPBT, PEBT
PERDIDAS = {1: (1.0164, 1.0161, 1.0503, 1.0563), 3: (1.0297, 1.0306, 1.1231, 1.1306),
            4: (1.0267, 1.0274, 1.0821, 1.0897), 5: (1.0180, 1.0201, 1.0588, 1.0681)}

# Proporciones de costo BT 2024 por área típica (D. 5T/2024, 7.8 d): (IB1, OB1, AB1, IB2, OB2, AB2).
# Grupo 1 se indexa con IPC; grupo 2 con CPI x dólar. IB = inversión, OB = operación, AB = impuestos.
PESOS_CDBT = {
    1: (0.2022, 0.3497, 0.0355, 0.3058, 0.0635, 0.0433),
    2: (0.1098, 0.6372, 0.0184, 0.1730, 0.0346, 0.0270),
    3: (0.1289, 0.4814, 0.0218, 0.2865, 0.0403, 0.0411),
    4: (0.1203, 0.4497, 0.0207, 0.3063, 0.0585, 0.0445),
    5: (0.1018, 0.4512, 0.0171, 0.2863, 0.1012, 0.0424),
    6: (0.0905, 0.4179, 0.0147, 0.3229, 0.1087, 0.0453),
    7: (0.1068, 0.6135, 0.0178, 0.1823, 0.0528, 0.0268),
    8: (0.0932, 0.5187, 0.0143, 0.2518, 0.0850, 0.0370),
    9: (0.0638, 0.5740, 0.0096, 0.1937, 0.1303, 0.0286),
    10: (0.1050, 0.4097, 0.0164, 0.3228, 0.0989, 0.0472),
    11: (0.0961, 0.5147, 0.0152, 0.2634, 0.0718, 0.0388),
    12: (0.0827, 0.5522, 0.0129, 0.2253, 0.0949, 0.0320),
}

# Parámetros 2024 por empresa (informe técnico D. 5T/2024):
#   id = código CNE; area = área típica (1.2); beta = aportes de terceros (7.8);
#   facd/facf/facp = factores de ajuste (7.9, 7.10); mod = modulación BT_AA (7.11);
#   nhudb/nhunb = horas de uso (7.5)
EMPRESAS = {
    "CHILQUINTA": dict(id=6, area=3, beta=0.987, facd=1.021688, facf=0.954581, facp=1.026783,
                       mod=0.9810, nhudb=499, nhunb=457, comuna="Valparaíso"),
    "ENEL": dict(id=10, area=1, beta=0.976, facd=0.994051, facf=0.972681, facp=1.019637,
                 mod=0.9123, nhudb=418, nhunb=480, comuna="Santiago"),
    "CGE": dict(id=18, area=4, beta=0.986, facd=1.014287, facf=0.964091, facp=1.057370,
                mod=0.9925, nhudb=535, nhunb=435, comuna="Rancagua"),
    "SAESA": dict(id=23, area=5, beta=0.995, facd=0.944683, facf=0.927972, facp=0.972358,
                  mod=1.0000, nhudb=468, nhunb=407, comuna="Osorno"),
}

# Cargo por servicio público + FET por tramo de consumo mensual, $/kWh sin IVA (Res. Ex. CNE 662/2026)
CSP_BASE = 0.911
FET_TRAMOS = [(350, 0.000), (500, 0.964), (1000, 2.170), (5000, 3.013), (float("inf"), 3.375)]

# Cargos de transmisión BT, $/kWh sin IVA. Res. Ex. CNE 312/2026 (2S-2026) y 719/2026 (1S-2027).
# comunes = dedicado + nacional + exenciones + reducción pago generadores + retiros + SSCC
TRANSMISION = {
    "2026-2": {"dedicado": 0.023, "comunes": 0.023 + 4.119 + 2.524 + 1.185 + 1.860 + 0.265,
               "zonal": {"A": 15.587, "B": 16.973, "C": 22.161, "D": 7.242, "E": 16.505, "F": 16.356}},
    "2027-1": {"dedicado": 0.146, "comunes": 0.146 + 3.743 + 2.714 + 1.265 + 1.982 + 0.226,
               "zonal": {"A": 8.315, "B": 20.569, "C": 22.571, "D": 6.104, "E": 15.988, "F": 20.699}},
}
# Cargo zonal 1S-2027 por nivel de tensión (Res. Ex. CNE 719/2026, Tabla N° 1), $/kWh sin IVA.
# "Tx<25" aplica a clientes conectados en distribución (AT y BT de la distribuidora).
ZONAL_TENSION_2027_1 = {
    "A": {220: 0.869, 154: 0.869, 110: 4.793, 66: 5.876, 44: 5.876, 33: 5.876},
    "B": {220: 1.657, 154: 1.657, 110: 11.390, 66: 15.148, 44: 15.148, 33: 15.148},
    "C": {220: 1.435, 154: 1.435, 110: 11.866, 66: 14.687, 44: 17.076, 33: 17.076},
    "D": {220: 0.163, 154: 0.163, 110: 3.272, 66: 3.272, 44: 3.308, 33: 3.308},
    "E": {220: 0.504, 154: 3.855, 110: 4.748, 66: 11.384, 44: 11.384, 33: 11.510},
    "F": {220: 0.828, 154: 0.828, 110: 6.228, 66: 14.580, 44: 14.580, 33: 14.580},
}
ZONAL_TENSION = {"2027-1": ZONAL_TENSION_2027_1}


def _cargar_transmision_proyectada():
    """Agrega 2S-2027, 1S-2028 y 2S-2028 desde datos/cargos_transmision_proyectados.csv.

    Ese archivo lo genera proyectar_transmision.py con la regla de la planilla CNE (Res. Ex. 719/2026).
    Si no existe, los semestres futuros usan los cargos de 1S-2027.
    """
    ruta = Path(__file__).resolve().parents[1] / "datos" / "cargos_transmision_proyectados.csv"
    if not ruta.exists():
        return
    d = pd.read_csv(ruta, dtype={"nivel": str, "sistema": str}, keep_default_na=False)
    for sem, g in d[d.semestre != "2027-1"].groupby("semestre"):
        c = g[g.componente != "zonal"].set_index("componente").cargo_kwh
        z = g[g.componente == "zonal"]
        TRANSMISION[sem] = {
            "dedicado": c["dedicado"],
            "comunes": c[["dedicado", "nacional", "exenciones", "cni", "retiro", "sscc"]].sum(),
            "zonal": z[z.nivel == "Tx < 25"].set_index("sistema").cargo_kwh.to_dict(),
        }
        ZONAL_TENSION[sem] = {s: {int(n): v for n, v in zz[zz.nivel != "Tx < 25"].set_index("nivel").cargo_kwh.items()}
                              for s, zz in z.groupby("sistema")}


_cargar_transmision_proyectada()
MPC_2028 = 9.0   # Ley 21.667: el cargo MPC baja a 9 $/kWh en 2028 (base ene-2028)
NT_2028 = 5.2    # componente NT Ley 21.833 (ITP PNP ene-2027, Tabla 15) - referencia
# IPC real usado en las reglas de reajuste del cargo MPC (serie CNE anexos ITP, INE)
IPC_HIST = {"2026-03": 146.99, "2026-07": 149.24, "2026-09": 150.76}
MPC_1S2027 = 24.568   # ITD PNP ene-2027 rectificado, sec. Saldos Finales Restantes (IPC sep-2026)

# Pliego real Chilquinta BT1a, Calle Larga, aéreo, dic-2026 (con IVA), solo para validar
PLIEGO_REAL_CHILQUINTA_DIC26 = {"cargo_fijo": 1263.16, "distribucion": 44.395, "energia": 176.601,
                                "compras_potencia": 33.965, "transmision": 38.243}

# Índices reales publicados por la CNE (mes del índice -> valores)
INDICES_REALES = {
    "2026-08": {"IPC": 150.17, "CPI": 334.980, "D": 917.66},   # serie CNE (anexos ITP)
    "2026-10": {"IPC": 151.47, "CPI": 337.511, "D": 982.28},   # Res. Ex. CNE 666/2026
    "2026-11": {"IPC": 152.32, "CPI": 336.040, "D": 999.24},   # Res. Ex. CNE 737/2026
}


def mes_indice(mes_tarifa):
    """Mes de los índices que usa una tarifa: el segundo mes anterior."""
    return str(pd.Period(mes_tarifa, "M") - 2)


def semestre(mes):
    p = pd.Period(mes, "M")
    return f"{p.year}-{1 if p.month <= 6 else 2}"


def index_cdbt(area, ipc, cpi, d, beta=1.0, t=0.27, t0=0.27):
    """Index(CDBT0)/CDBT0 según el numeral 7.8 b del D. 5T/2024 (t = tasa de impuesto a la renta)."""
    ib1, ob1, ab1, ib2, ob2, ab2 = PESOS_CDBT[area]
    imp = (t / t0) * (1 - t0) / (1 - t)
    return ((ib1 * beta + ob1 + ab1 * imp) * ipc / IPC0
            + (ib2 * beta + ob2 + ab2 * imp) * (cpi * d) / (CPI0 * D0))


def cargo_servicio_publico(kwh_mes, mes=None):
    """CSP base + FET según el tramo de consumo del mes ($/kWh, sin IVA).

    Res. Ex. CNE 662/2026 (año 2027). Para 2028 se aplica la regla de esa misma resolución
    (art. 212°-13 LGSE): el CSP FET es el máximo legal reajustado por IPC hasta el último IPC
    disponible al fijar (oct-2027 en vez de oct-2026), mientras el FET no llegue a US$ 500 millones.
    El CSP base (presupuesto CEN + Panel / energía) se mantiene: el presupuesto 2028 aún no existe.
    """
    factor = 1.0
    if mes is not None and str(mes) >= "2028-01":
        ipc = tabla_indices().IPC
        factor = ipc["2027-10"] / 151.47          # IPC oct-2026 (Res. Ex. CNE 666/2026)
    for limite, fet in FET_TRAMOS:
        if kwh_mes <= limite:
            return CSP_BASE + fet * factor


def datos_comuna(empresa, comuna, sistema=None):
    """Precios traspasables, sistema zonal, FSTCD y FETR de una empresa y comuna.

    Se filtra por id de la distribuidora Y por su nombre: bajo un mismo id del decreto PNP aparecen
    otras concesionarias del grupo (CONAFE y EMELAT bajo CGE, LUZANDES bajo Enel), que tienen su
    propio FETR. Los nombres de comuna se comparan sin distinguir mayúsculas ("Viña Del Mar" del ITD
    ene-2027 = "Viña del Mar" del D. 8T/2026). El FETR se toma del mismo sistema zonal que el precio.
    """
    e = EMPRESAS[empresa]
    clave = comuna.casefold()
    pr = pd.read_csv(DATOS / "precios_traspasables_comuna.csv")
    fs = pd.read_csv(DATOS / "fstcd_comuna.csv")
    fe = pd.read_csv(DATOS / "fetr_comuna.csv")
    pr = pr[(pr.id_dx == e["id"]) & (pr.comuna.astype(str).str.casefold() == clave)].set_index("semestre")
    fs = fs[(fs.id_dx == e["id"]) & (fs.empresa == empresa) & (fs.comuna.str.casefold() == clave)]
    fe = fe[(fe.id_dx == e["id"]) & (fe.distribuidora == empresa) & (fe.comuna.str.casefold() == clave)]
    if sistema is not None:                       # comunas con dos sistemas zonales (ej. Valdivia)
        pr = pr[pr.sistema_zonal == sistema]
    if pr.empty or fs.empty or fe.empty:
        raise ValueError(f"Falta información para {empresa} / {comuna}")
    if pr.index.duplicated().any():
        raise ValueError(f"{empresa} / {comuna} tiene más de un sistema zonal en el decreto PNP")
    sist = pr.loc[pr.index.max(), "sistema_zonal"]
    fe = fe[fe.sistema_zonal.str.endswith(sist)] if (fe.sistema_zonal.str.endswith(sist)).any() else fe
    fe = fe.drop_duplicates("semestre").set_index("semestre")
    return pr, float(fs.fstcd_cdbt.iloc[0]), fe.fetr_res


def cargos_mpc(mes):
    """(Componente Saldo Final Restante, Componente NT) del cargo MPC en $/kWh para un mes de tarifa.

    Reglas de la Ley 21.472 modificada por las leyes 21.667 y 21.833, tal como las aplica el ITD PNP
    ene-2027 (sec. Saldos Finales Restantes): reajuste SEMESTRAL por IPC con el IPC del cuarto mes
    anterior al inicio del período (septiembre para enero, marzo para julio).
      * 2024-2027: 22 $/kWh base IPC ene-2024 (1S-2027 = 24,568 con IPC sep-2026).
      * 2028-2035: 9 $/kWh base IPC ene-2028 + componente NT 5 $/kWh base IPC jul-2026.
    """
    ind = tabla_indices().IPC.to_dict()
    ipc = {**IPC_HIST, **ind}
    anio, sem2 = int(mes[:4]), int(mes[5:7]) >= 7
    mes_ipc = f"{anio}-03" if sem2 else f"{anio - 1}-09"
    if anio <= 2027:
        if not sem2 and anio == 2027:
            return MPC_1S2027, 0.0
        return MPC_1S2027 * ipc[mes_ipc] / ipc["2026-09"], 0.0
    nt = 5.0 * ipc[mes_ipc] / ipc["2026-07"]
    mpc = MPC_2028 if not sem2 else MPC_2028 * ipc[mes_ipc] / ipc[f"{anio}-01"]   # 1S: base ene
    return mpc, nt


def factores_pnp(id_dx, mes):
    """Factores (energía, potencia) del PNP de la fijación vigente en `mes` respecto de ene-2027.

    Salen de src/proyectar_pnp.py, que aplica la regla del decreto PNP (indexación de contratos +
    promedio por distribuidora + dólar tarifario) a los índices proyectados.
    """
    sem = semestre(mes)
    ruta = DATOS / "factores_pnp_proyectados.csv"
    if sem <= "2027-1" or not ruta.exists():
        return 1.0, 1.0
    f = pd.read_csv(ruta)
    f = f[(f.semestre == sem) & (f.id_dx == id_dx)]
    if f.empty:
        return 1.0, 1.0
    return f.k_energia.mean(), f.k_potencia.mean()


def supuestos_semestre(mes, pr, fetr):
    """Pe***, Pp***, FETR y semestre de transmisión aplicables a un mes de tarifa.

    Desde 2S-2027 el PNP se proyecta con la regla del decreto (factores_pnp): el precio en la
    subestación (Pe** − ajustes de la comuna) se multiplica por el factor; los ajustes de la comuna
    (CD_RGL, C7T) y FETR se mantienen en su valor de 1S-2027 (no hay norma que los proyecte).
    El cargo MPC y la componente NT siguen su regla legal de reajuste (cargos_mpc).
    """
    sem = semestre(mes)
    if sem == "2026-2":
        return pr.loc["2026-2", "Pe3"], pr.loc["2026-2", "Pp3"], fetr["2026-2"], "2026-2"
    base = pr.loc["2027-1"]
    ke, kp = factores_pnp(int(base.id_dx), mes)
    pe_se = base.Pe2 - base.CD_RGL - base.C7T
    pe2 = pe_se * ke + base.CD_RGL + base.C7T
    mpc, nt = cargos_mpc(mes)
    sem_tx = sem if sem in TRANSMISION else "2027-1"    # transmisión proyectada por semestre
    return pe2 + mpc + nt, base.Pp3 * kp, fetr["2027-1"], sem_tx


def precio_sin_mpc(mes, pr):
    """(Pe**, Pp**) de la comuna sin cargo MPC, con la misma proyección que supuestos_semestre."""
    sem = semestre(mes)
    if sem == "2026-2":
        return pr.loc["2026-2", "Pe2"], pr.loc["2026-2", "Pp2"]
    base = pr.loc["2027-1"]
    ke, kp = factores_pnp(int(base.id_dx), mes)
    return (base.Pe2 - base.CD_RGL - base.C7T) * ke + base.CD_RGL + base.C7T, base.Pp2 * kp


def pliego_mes(empresa, comuna, mes, indices, datos=None):
    """Líneas del pliego BT1a (con IVA) de un mes de tarifa, calculadas solo desde la norma."""
    e = EMPRESAS[empresa]
    pr, fstcd, fetr = datos or datos_comuna(empresa, comuna)
    r = indices.loc[mes_indice(mes)]
    pe3, pp3, fetr_m, sem_tx = supuestos_semestre(mes, pr, fetr)
    ppat, peat, ppbt, pebt = PERDIDAS[e["area"]]
    sist = pr.loc["2027-1", "sistema_zonal"]
    cdbt = CDBT0[e["area"]] * index_cdbt(e["area"], r.IPC, r.CPI, r.D, beta=e["beta"])
    return {
        "mes_tarifa": mes, "mes_indices": mes_indice(mes),
        "cargo_fijo": e["facf"] * CFE0[e["area"]] * r.IPC / IPC0 * (1 + IVA),
        "distribucion": (1 + fetr_m) * fstcd * e["mod"] * e["facd"] * cdbt / e["nhudb"] * (1 + IVA),
        "energia": pe3 * peat * pebt * (1 + IVA),
        "compras_potencia": e["facp"] * pp3 * ppat * ppbt / e["nhunb"] * (1 + IVA),
        "transmision": (TRANSMISION[sem_tx]["comunes"] + TRANSMISION[sem_tx]["zonal"][sist]) * (1 + IVA),
    }


def cuenta(fila, kwh):
    """Cuenta mensual BT1a ($, con IVA) para un consumo dado."""
    variable = fila["energia"] + fila["compras_potencia"] + fila["distribucion"] + fila["transmision"]
    return fila["cargo_fijo"] + kwh * variable + kwh * cargo_servicio_publico(kwh, fila.get("mes_tarifa"))


def tabla_indices():
    """Índices reales + supuestos mensuales (datos/supuestos_indices_mensual.csv), por mes del índice."""
    sup = pd.read_csv(DATOS / "supuestos_indices_mensual.csv", dtype={"mes": str})
    reales = pd.DataFrame([{"mes": k, **v} for k, v in INDICES_REALES.items()])
    ind = pd.concat([reales, sup[["mes", "IPC", "CPI", "D"]]]).drop_duplicates("mes")
    return ind.sort_values("mes").set_index("mes")


def validar():
    """Calcula el pliego de dic-2026 de Chilquinta (Calle Larga) y lo compara con el real."""
    ind = tabla_indices()
    calc = pliego_mes("CHILQUINTA", "Calle Larga", "2026-12", ind)
    print("Validación Chilquinta BT1a, Calle Larga, aéreo, dic-2026 (calculado solo desde la norma)")
    for linea, real in PLIEGO_REAL_CHILQUINTA_DIC26.items():
        err = 100 * (calc[linea] / real - 1)
        print(f"  {linea:17s} calculado {calc[linea]:10.3f}  real {real:10.3f}  error {err:+.3f} %")


def proyectar(empresa, comuna, kwh, desde="2026-12"):
    ind = tabla_indices()
    datos = datos_comuna(empresa, comuna)
    filas = []
    for m in pd.period_range(desde, HASTA, freq="M"):
        f = pliego_mes(empresa, comuna, str(m), ind, datos)
        f[f"cuenta_{kwh:g}kwh"] = cuenta(f, kwh)
        filas.append({"empresa": empresa, "comuna": comuna, **f})
    return pd.DataFrame(filas)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--validar", action="store_true")
    p.add_argument("--empresa", choices=list(EMPRESAS), help="por defecto, las 4 empresas")
    p.add_argument("--comuna", help="por defecto, la comuna principal de cada empresa")
    p.add_argument("--kwh", type=float, default=180, help="consumo mensual para la cuenta tipo")
    args = p.parse_args()
    if args.validar:
        validar()
        return
    empresas = [args.empresa] if args.empresa else list(EMPRESAS)
    res = pd.concat([proyectar(e, args.comuna or EMPRESAS[e]["comuna"], args.kwh) for e in empresas])
    salida = DATOS / "pliego_bt1_proyectado.csv"
    res.round(3).to_csv(salida, index=False)
    col = f"cuenta_{args.kwh:g}kwh"
    resumen = res[res.mes_tarifa.isin(["2026-12", "2027-01", "2027-12", "2028-01", "2028-12"])]
    print(resumen.pivot(index="mes_tarifa", columns="empresa", values=col).round(0).to_string())
    print(f"\nDetalle por línea en {salida}")


if __name__ == "__main__":
    main()
