r"""
Cuenta mensual de un cliente LIBRE (2027-2028) con el mismo perfil horario que perfiles.py.

  Componente ($ con IVA)        Cálculo                                                  Fuente / supuesto
  ---------------------------   ------------------------------------------------------   --------------------------------------
  Energía                       Σ_h E_h · (CMg_h + margen) · dólar / 1000                CMg horario de la barra (CEN), "año
                                                                                         tipo" = últimos 12 meses; dólar EEE
  Potencia                      P_punta · precio de potencia                             P_punta = demanda media en horas de
                                                                                         punta (18-22 h, abr-sep, días hábiles);
                                                                                         precio = PNPP del decreto PNP (proxy)
  Transmisión                   E_mes · (cargos comunes sin dedicado + zonal)            Res. Ex. CNE 312/2026 y 719/2026
  Servicio público + FET        E_mes · (0,911 + FET del tramo)                          Res. Ex. CNE 662/2026
  Componente NT (desde 2028)    E_mes · 5,2                                              Ley 21.833 (solo libres con peaje Dx)

Escenario "contrato" (--escenario contrato, el caso normal de un cliente libre):
  Energía + potencia = E_mes · PMM VL · IPC_mes / IPC_base
  PMM VL = precio medio de los contratos de clientes libres que informan los generadores a la CNE
  ("Precio Medio de Mercado", publicación dic-2026: 93,709 $/kWh, ventana jun-sep 2026, en $ reales
  con el IPC de nov-2026). Se supone que el precio real se mantiene y se indexa con el IPC proyectado.

Supuestos declarados (versión 1):
  * El CMg de 2027-2028 repite, mes calendario a mes calendario, el CMg medio por tipo de día y hora
    de los últimos 12 meses disponibles (escenario "año tipo"; el modelo de CMg da solo 1 a 7 días).
  * margen: lo que cobra el suministrador sobre el CMg (USD/MWh); por defecto 0 (pase directo).
  * Precio de potencia: precio nudo de potencia de la comuna (PNPP) como aproximación del precio de
    nudo de corto plazo de potencia en la barra. Horas de punta por verificar con la CNE.
  * No incluye el peaje de distribución de clientes libres conectados en redes de distribución.

Uso:
    py src\precio_libre.py --familia C1 --barra QUILLOTA______220 --empresa CHILQUINTA --comuna Quillota
      --cmg-dir ..\modelo_cmg\datos\horario      (solo la primera vez por barra; guarda el año tipo)
"""
import argparse
import sys
from pathlib import Path

import holidays
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import perfiles as pf
import tarifas_reguladas as tr          # noqa: E402
import pliego_bt1 as pl        # noqa: E402

DATOS = pf.DATOS
IVA = 0.19
PUNTA_HORAS = range(18, 22)          # 18:00 a 21:59
PUNTA_MESES = range(4, 10)           # abril a septiembre


def dia_tipo(fechas):
    """'A' para día hábil, 'B' para sábado, domingo o feriado."""
    fechas = pd.DatetimeIndex(fechas)
    fer = holidays.Chile(years=sorted(set(fechas.year)))
    es_b = (fechas.dayofweek >= 5) | pd.Series(fechas.date).isin(fer).to_numpy()
    return np.where(es_b, "B", "A")


def cmg_anio_tipo(barra, cmg_dir=None):
    """CMg medio (USD/MWh) por mes calendario, tipo de día y hora de los últimos 12 meses."""
    cache = DATOS / f"cmg_anio_tipo_{barra}.csv"
    if cache.exists() and cmg_dir is None:
        return pd.read_csv(cache).set_index(["mes_cal", "tipo_dia", "hora"]).cmg
    if cmg_dir is None:
        raise ValueError(f"No existe {cache.name}: corre una vez con --cmg-dir")
    archivos = sorted(Path(cmg_dir).glob("*.parquet"))[-12:]
    partes = []
    for f in archivos:
        d = pd.read_parquet(f, filters=[("barra", "==", barra)])
        partes.append(d[d.hora <= 23])          # la hora 24 aparece solo en cambios de horario
    d = pd.concat(partes)
    if d.empty:
        raise ValueError(f"La barra {barra} no aparece en {cmg_dir}")
    d["mes_cal"] = d.fecha.dt.month
    d["tipo_dia"] = dia_tipo(d.fecha)
    t = d.groupby(["mes_cal", "tipo_dia", "hora"]).cmg.mean()
    t.round(3).reset_index().to_csv(cache, index=False)
    print(f"Año tipo de CMg {barra}: {archivos[0].stem} a {archivos[-1].stem} -> {cache.name}")
    return t


PMM_VL = 93.709        # $/kWh, CNE "Precio Medio de Mercado" publicado el 07-12-2026
IPC_BASE_PMM = 152.32  # IPC de nov-2026 (mes anterior a la publicación)


H_ML = 3   # meses en que el ML le gana a la persistencia (modelo_pmm, U de Theil < 1 hasta h = 3)


def pmm_pronosticado(modelo, ipc):
    """PMM VL mensual ($/kWh) pronosticado por modelo_pmm (resultados/pronostico_pmm.csv).

    modelo = "Hibrido": Ridge en los primeros H_ML meses (el mejor a corto plazo en la prueba) y
    desde ahí persistencia del último valor de Ridge, indexada por el IPC proyectado (a 6-24 meses
    ningún modelo de ML le ganó a la persistencia).
    """
    ruta = DATOS.parents[1] / "modelo_pmm" / "resultados" / "pronostico_pmm.csv"
    p = pd.read_csv(ruta, parse_dates=["mes"])
    p["mes"] = p.mes.dt.strftime("%Y-%m")
    if modelo != "Hibrido":
        p = p[p.modelo == modelo]
        if p.empty:
            raise ValueError(f"El modelo {modelo} no está en {ruta}")
        return p.set_index("mes").pmm_vl
    r = p[p.modelo == "Ridge"].set_index("mes").pmm_vl
    corte = r.index[H_ML - 1]
    serie = r.copy()
    for m in r.index[H_ML:]:
        serie[m] = r[corte] * ipc[m] / ipc[corte]
    return serie


def cuenta_libre(perfil, cmg, empresa, comuna, margen=0.0, escenario="spot", modelo_pmm=None, kv=None):
    """Tabla mensual de la cuenta libre ($ con IVA) para un perfil horario (fecha_hora, tipo_dia, kwh)."""
    pr, _, _ = pl.datos_comuna(empresa, comuna)
    ind = pd.read_csv(DATOS / "supuestos_indices_mensual.csv", dtype={"mes": str}).set_index("mes")
    dolar, ipc = ind.D, ind.IPC
    pmm = pmm_pronosticado(modelo_pmm, ipc) if modelo_pmm else None
    p = perfil.copy()
    p["mes"] = p.fecha_hora.dt.to_period("M").astype(str)
    clave = pd.MultiIndex.from_arrays([p.fecha_hora.dt.month, p.tipo_dia, p.fecha_hora.dt.hour])
    p["cmg"] = cmg.reindex(clave).to_numpy()
    p["usd"] = p.kwh * (p.cmg + margen) / 1000
    # potencia en punta: demanda media (kW = kWh en 1 h) en horas de punta de días hábiles abr-sep
    punta = p[(p.tipo_dia == "A") & p.fecha_hora.dt.hour.isin(PUNTA_HORAS)
              & p.fecha_hora.dt.month.isin(PUNTA_MESES)]
    p_punta = punta.groupby(punta.fecha_hora.dt.year).kwh.mean()
    filas = []
    for mes, g in p.groupby("mes"):
        e = g.kwh.sum()
        anio = int(mes[:4])
        sem_pnp = "2026-2" if mes < "2027-01" else "2027-1"
        sem_tx = pl.semestre(mes) if pl.semestre(mes) in pl.TRANSMISION else "2027-1"
        tx = pl.TRANSMISION[sem_tx]
        dedicado = tx["dedicado"]                                  # cargo dedicado: solo regulados
        sist = pr.loc["2027-1", "sistema_zonal"]
        zonal = tx["zonal"][sist] if kv is None else pl.ZONAL_TENSION.get(sem_tx, pl.ZONAL_TENSION_2027_1)[sist][kv]   # por tensión
        tx_kwh = tx["comunes"] - dedicado + zonal
        nt = pl.cargos_mpc(mes)[1]
        if escenario == "contrato":
            if pmm is not None:                                  # pronóstico ML del PMM VL
                energia = e * pmm[mes]
            else:                                                # persistencia real + IPC
                energia = e * PMM_VL * ipc[mes] / IPC_BASE_PMM   # monómico: incluye la potencia
            potencia = 0.0
        else:
            energia = g.usd.sum() * dolar[mes]
            potencia = p_punta[anio] * pr.loc[sem_pnp, "PNPP"]
        fila = {
            "mes": mes, "kwh": e,
            "cmg_medio_usd_mwh": (g.kwh * g.cmg).sum() / e * 1,
            "energia": energia,
            "potencia": potencia,
            "transmision": e * tx_kwh,
            "servicio_publico": e * pl.cargo_servicio_publico(e, mes),
            "cargo_nt": e * nt,
        }
        for k in ["energia", "potencia", "transmision", "servicio_publico", "cargo_nt"]:
            fila[k] *= 1 + IVA                      # todas las columnas en $ con IVA
        fila["total"] = sum(fila[k] for k in ["energia", "potencia", "transmision", "servicio_publico", "cargo_nt"])
        fila["$/kWh"] = fila["total"] / e
        filas.append(fila)
    return pd.DataFrame(filas).set_index("mes")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--boletas", default=str(DATOS / "mis_boletas.csv"))
    a.add_argument("--familia", choices=list(pf.FAMILIAS), default="C1")
    a.add_argument("--barra", required=True, help="nombre como en el CEN, ej. QUILLOTA______220")
    a.add_argument("--empresa", choices=list(pl.EMPRESAS), required=True)
    a.add_argument("--comuna", required=True)
    a.add_argument("--margen", type=float, default=0.0, help="USD/MWh sobre el CMg")
    a.add_argument("--escenario", choices=["spot", "contrato"], default="contrato",
                   help="spot = CMg horario + margen; contrato = PMM VL de la CNE indexado por IPC")
    a.add_argument("--modelo-pmm", default="Hibrido",
                   help="Hibrido (Ridge 3 meses + persistencia con IPC), Persistencia, Ridge, MLP, "
                        "LSTM, GRU o CNN (de modelo_pmm); 'ninguno' = PMM VL fijo indexado por IPC")
    a.add_argument("--nivel", choices=["AT", "BT", "transmision"], default="AT",
                   help="dónde se conecta el libre: AT o BT de la distribuidora (paga peaje de "
                        "distribución) o directo a transmisión (no lo paga)")
    a.add_argument("--r-mpc", type=int, choices=[0, 1], default=1,
                   help="1 = cliente que migra hoy a libre (paga cargo MPC vía peaje hasta 2035); "
                        "0 = libre antiguo")
    a.add_argument("--cmg-dir", help="carpeta modelo_cmg\\datos\\horario (solo la primera vez)")
    args = a.parse_args()

    kwh = pf.leer_boletas(args.boletas)
    perfil = pd.concat([pf.perfil_horario(kwh, args.familia, y) for y in (2026, 2027, 2028)])
    perfil_fut = perfil[perfil.fecha_hora >= "2027-01-01"]
    cmg = cmg_anio_tipo(args.barra, args.cmg_dir)
    # tensión de conexión: en distribución rige el cargo zonal "Tx<25"; en transmisión, el de la barra
    kv = int(args.barra.split("_")[-1]) if args.nivel == "transmision" else None
    libre = cuenta_libre(perfil_fut, cmg, args.empresa, args.comuna, args.margen, args.escenario,
                         None if args.modelo_pmm == "ninguno" else args.modelo_pmm, kv)
    # peaje de distribución (solo si el libre cuelga de la red de la distribuidora)
    if args.nivel == "transmision":
        libre["peaje_distribucion"] = 0.0      # nota: un libre en transmisión que migra igual paga MPC
    else:
        peaje = tr.peaje_distribucion(perfil, args.empresa, args.comuna, args.nivel, r_mpc=args.r_mpc)
        libre = libre.join(peaje)
    libre["total"] += libre.peaje_distribucion
    libre["$/kWh"] = libre.total / libre.kwh

    # comparación con la tarifa regulada que le corresponde al mismo cliente
    if args.familia.startswith("R"):
        reg = pl.proyectar(args.empresa, args.comuna, 0, desde="2027-01").set_index("mes_tarifa")
        libre["regulado"] = [pl.cuenta(reg.loc[m], k) for m, k in libre.kwh.items()]
        opcion = "BT1a"
    else:
        nivel = "BT" if args.nivel == "BT" else "AT"
        opciones = [o for o in tr.OPCIONES if o.startswith(nivel)]
        regs = tr.cuentas_reguladas(perfil, args.empresa, args.comuna, opciones)
        opcion = regs.loc[regs.index < "2028", opciones].sum().idxmin()   # la más barata en 2027
        libre["regulado"] = regs[opcion]
    libre["ahorro_libre"] = libre.regulado - libre.total
    salida = DATOS / f"cuenta_libre_{args.escenario}_{args.familia}_{args.barra}.csv"
    libre.round(2).to_csv(salida)
    print(f"Escenario {args.escenario} (PMM: {args.modelo_pmm}), familia {args.familia}, barra {args.barra}, "
          f"{args.empresa}/{args.comuna}, conexión {args.nivel}, margen {args.margen} USD/MWh")
    print(f"Tarifa regulada de comparación: {opcion} (la más barata para este perfil)")
    print(libre.round(0).to_string())
    for y, t in libre.groupby(libre.index.str[:4])[["total", "regulado"]].sum().iterrows():
        print(f"{y}: libre ${t.total:,.0f}  |  regulado {opcion} ${t.regulado:,.0f}  |  "
              f"ahorro {1 - t.total / t.regulado:.1%}".replace(",", "."))
    print(f"Detalle en {salida}")


if __name__ == "__main__":
    main()
