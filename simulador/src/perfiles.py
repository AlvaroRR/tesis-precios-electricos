r"""
Perfil horario de un cliente a partir de sus 12 boletas.

Reparte el consumo de cada mes en sus horas con la fórmula

    E(d, h) = E_m · w(τ_d) · s(τ_d, h) / Σ_{d' ∈ m} w(τ_d')

    E_m       consumo del mes según la boleta (kWh)
    τ_d       tipo de día: A = lunes a viernes hábil, B = sábado, domingo o feriado
    w(τ)      peso diario relativo (w_A = 1, w_B = wB/wA)
    s(τ, h)   fracción de la energía diaria que cae en la hora h (Σ_h s = 1)

Así la suma de cada mes da exactamente lo de la boleta. Para 2027 y 2028 se usa el consumo del
mismo mes calendario de la boleta ("año tipo", sin crecimiento).

Formas base: retiros horarios del CEN, junio 2025 (datos\formas_horarias_cen.csv, ver
formas_desde_cen.py). Las familias residenciales se construyen modificando la forma medida
(supuestos declarados en FAMILIAS).

Entrada: datos\mis_boletas.csv con columnas mes (AAAA-MM) y kwh, 12 filas.

Uso:
    py src\perfiles.py --familia R1
    py src\perfiles.py --familia R --empresa CHILQUINTA --comuna "Valparaíso"
"""
import argparse
from pathlib import Path

import holidays
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos"

# Familias de perfil: forma base del CEN + modificación (supuesto) + peso del día B.
#   base      : tipo de retiro del CEN cuya forma se usa
#   mediodia  : factor sobre las horas 9-17 del día A (R1: la casa está vacía)
#   plano     : mezcla con un perfil plano de 8 a 23 h (R3: alguien en casa todo el día)
#   wB_wA     : None = el medido en el CEN; un número = supuesto
FAMILIAS = {
    # Familias medidas: forma y peso del día B tal como salen de los retiros del CEN (sin supuestos)
    "R": dict(nombre="Hogar (regulados medidos CEN)", base="R", mediodia=1.0, plano=0.0, wB_wA=None),
    # R1 y R3 son solo escenarios de SENSIBILIDAD: sus ajustes no salen de datos ni de norma
    "R1": dict(nombre="Hogar, trabaja fuera", base="R", mediodia=0.6, plano=0.0, wB_wA=1.15),
    "R2": dict(nombre="Hogar, teletrabajo o híbrido (= R con wB/wA 1)", base="R", mediodia=1.0, plano=0.0, wB_wA=1.00),
    "R3": dict(nombre="Hogar con alguien todo el día", base="R", mediodia=1.0, plano=0.5, wB_wA=1.00),
    "C1": dict(nombre="Comercio u oficina (libres en distribución)", base="L_D", mediodia=1.0,
               plano=0.0, wB_wA=None),
    "I1": dict(nombre="Industria continua (libres en transmisión)", base="L", mediodia=1.0,
               plano=0.0, wB_wA=None),
}


def formas_familia(familia):
    """Devuelve s (DataFrame 24 x {A, B}, columnas suman 1) y w_B para una familia."""
    f = FAMILIAS[familia]
    cen = pd.read_csv(DATOS / "formas_horarias_cen.csv")
    cen = cen[cen.tipo_cen == f["base"]]
    s = cen.pivot(index="hora", columns="tipo_dia", values="fraccion")
    s.loc[9:17, "A"] *= f["mediodia"]
    if f["plano"] > 0:
        plano = pd.Series(np.where((s.index >= 8) & (s.index <= 23), 1.0, 0.0), index=s.index)
        plano /= plano.sum()
        s = (1 - f["plano"]) * s.div(s.sum()) + f["plano"] * pd.concat([plano, plano], axis=1,
                                                                        keys=["A", "B"])
    s = s.div(s.sum())
    w_b = f["wB_wA"] if f["wB_wA"] is not None else float(cen.wB_wA.iloc[0])
    return s, w_b


def leer_boletas(ruta):
    b = pd.read_csv(ruta, dtype={"mes": str})
    if len(b) != 12 or b.kwh.le(0).any():
        raise ValueError("mis_boletas.csv debe tener 12 meses con consumo mayor que 0")
    b["mes_cal"] = pd.PeriodIndex(b.mes, freq="M").month
    if b.mes_cal.nunique() != 12:
        raise ValueError("Las 12 boletas deben cubrir los 12 meses calendario (ene a dic)")
    return b.set_index("mes_cal").kwh


def perfil_horario(kwh_mes_cal, familia, anio):
    """Serie horaria (kWh) del año pedido, a partir del consumo por mes calendario."""
    s, w_b = formas_familia(familia)
    horas = pd.date_range(f"{anio}-01-01", f"{anio}-12-31 23:00", freq="h")
    dias = horas.normalize()
    feriados = holidays.Chile(years=anio)
    es_b = (dias.dayofweek >= 5) | pd.Series(dias.date).isin(feriados).to_numpy()
    tipo = np.where(es_b, "B", "A")
    w = np.where(es_b, w_b, 1.0)
    frac = s.to_numpy()[horas.hour, (tipo == "B").astype(int)]   # columnas: A=0, B=1
    peso = w * frac
    mes = horas.month
    suma_mes = pd.Series(peso).groupby(mes).transform("sum").to_numpy()
    e = kwh_mes_cal.reindex(mes).to_numpy() * peso / suma_mes
    return pd.DataFrame({"fecha_hora": horas, "tipo_dia": tipo, "kwh": e})


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--boletas", default=str(DATOS / "mis_boletas.csv"))
    p.add_argument("--familia", choices=list(FAMILIAS), default="R")
    p.add_argument("--anios", default="2027,2028")
    p.add_argument("--empresa", help="si se da, calcula la cuenta regulada BT1a de cada mes")
    p.add_argument("--comuna")
    args = p.parse_args()

    kwh = leer_boletas(args.boletas)
    perfiles = pd.concat([perfil_horario(kwh, args.familia, int(a)) for a in args.anios.split(",")])
    salida = DATOS / f"perfil_horario_{args.familia}.csv"
    perfiles.assign(kwh=perfiles.kwh.round(4)).to_csv(salida, index=False)

    mensual = perfiles.groupby(perfiles.fecha_hora.dt.to_period("M")).kwh.sum()
    control = pd.DataFrame({"kwh_perfil": mensual.round(2),
                            "kwh_boleta": kwh.reindex(mensual.index.month).to_numpy()})
    control["diferencia"] = (control.kwh_perfil - control.kwh_boleta).round(6)
    print(f"Familia {args.familia}: {FAMILIAS[args.familia]['nombre']}")
    print(f"Perfil horario guardado en {salida} ({len(perfiles)} horas)")

    dia = perfiles.groupby([perfiles.tipo_dia, perfiles.fecha_hora.dt.hour]).kwh.mean().unstack(0)
    print("\nConsumo medio por hora (kWh), día A y día B:")
    print(dia.round(3).T.to_string())

    if args.empresa:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import pliego_bt1 as pl
        comuna = args.comuna or pl.EMPRESAS[args.empresa]["comuna"]
        tabla = pl.proyectar(args.empresa, comuna, 0, desde="2027-01")
        tabla = tabla.set_index(pd.PeriodIndex(tabla.mes_tarifa, freq="M"))
        control["cuenta_regulada"] = [round(pl.cuenta(tabla.loc[m], k), 0) if m in tabla.index
                                      else np.nan for m, k in control.kwh_perfil.items()]
        print(f"\nCuenta regulada BT1a {args.empresa} / {comuna} ($ con IVA):")
    print("\n" + control.to_string())
    if "cuenta_regulada" in control:
        for a, t in control.groupby(control.index.year).cuenta_regulada.sum().items():
            print(f"Total {a}: ${t:,.0f}".replace(",", "."))


if __name__ == "__main__":
    main()
