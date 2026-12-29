"""
Análisis de sensibilidad de la comparación cliente libre vs regulado (2027–2028).

Cada proyección del simulador es un valor puntual. Este script mueve, de a uno,
los supuestos que no fija ninguna norma y repite TODA la cadena de cálculo:

    supuestos de índices -> PNP proyectado (proyectar_pnp.py)
                         -> cargos de transmisión (proyectar_transmision.py)
                         -> cuentas regulada y libre (precio_libre.py, perfiles.py)

Escenarios (cada uno respecto del caso base):
    dolar_+10 / dolar_-10   tipo de cambio proyectado ±10 %
    ipc_+1pp  / ipc_-1pp    inflación de Chile ±1 punto porcentual por año
    comb_+20  / comb_-20    Brent, WTI, Henry Hub, carbón y GNL ±20 %
    pmm_+10   / pmm_-10     precio de contratos libres (PMM VL pronosticado) ±10 %

Solo se alteran los meses marcados "supuesto" (los datos reales no se tocan).
Cada escenario corre en una copia temporal de simulador/ y modelo_pmm/, así que
los archivos originales no cambian.

Uso (desde la carpeta simulador):
    py src/sensibilidad.py --pnp "<ruta a Modelo PNP light 2027-01.xlsx>" --ctx "<ruta a CargoTransmisión1Sem2027_ITD.xlsx>"

Salida: datos/sensibilidad.csv y resultados en pantalla.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]          # carpeta simulador
PMM_DIR = RAIZ.parent / "modelo_pmm" / "resultados"

ESCENARIOS = {
    "base": {},
    "dolar_+10": {"D": 1.10}, "dolar_-10": {"D": 0.90},
    "ipc_+1pp": {"ipc_pp": +1.0}, "ipc_-1pp": {"ipc_pp": -1.0},
    "comb_+20": {"comb": 1.20}, "comb_-20": {"comb": 0.80},
    "pmm_+10": {"pmm": 1.10}, "pmm_-10": {"pmm": 0.90},
    # Escenarios combinados con nombre (se corren con --escenarios ... --salida datos/escenarios.csv)
    # Favorable al libre: dólar alto (sube el PNP y la tarifa regulada), contratos libres baratos.
    "favorable_libre": {"D": 1.10, "pmm": 0.90},
    # Desfavorable al libre: dólar bajo (baja la tarifa regulada), contratos libres caros.
    "desfavorable_libre": {"D": 0.90, "pmm": 1.10},
}
COMBUSTIBLES = ["brent", "wti", "henry_hub", "carbon", "gnl"]

# Casos que se evalúan: (nombre, argumentos de precio_libre.py)
COMERCIO = ["--familia", "C1", "--barra", "QUILLOTA______220", "--empresa", "CHILQUINTA",
            "--comuna", "Quillota", "--boletas", "datos/boletas_ejemplo_comercio.csv"]
CASOS = [("Comercio Quillota, libre en AT (migra hoy)", COMERCIO),
         ("Comercio Quillota, libre en 220 kV", COMERCIO + ["--nivel", "transmision"])]
HOGAR = ["--familia", "R", "--empresa", "ENEL", "--comuna", "Santiago",
         "--boletas", "datos/boletas_hogar_tipo_cne.csv"]


def alterar_supuestos(ruta: Path, cambio: dict):
    """Aplica el cambio del escenario solo a los meses proyectados."""
    s = pd.read_csv(ruta, dtype={"mes": str})
    fut = s["tipo"] != "real"
    if "D" in cambio:
        s.loc[fut, "D"] *= cambio["D"]
    if "comb" in cambio:
        s.loc[fut, COMBUSTIBLES] *= cambio["comb"]
    if "ipc_pp" in cambio:
        # La inflación anual cambia en ipc_pp puntos: el nivel se aleja de forma compuesta
        base = s.loc[~fut, "mes"].max()
        meses = (pd.PeriodIndex(s["mes"], freq="M") - pd.Period(base, "M")).map(lambda x: x.n)
        s.loc[fut, "IPC"] *= (1 + cambio["ipc_pp"] / 100) ** (meses[fut] / 12)
    s.to_csv(ruta, index=False)


def alterar_pmm(ruta: Path, factor: float):
    """Escala el PMM VL pronosticado (todos los modelos) desde el primer mes proyectado."""
    p = pd.read_csv(ruta)
    p.loc[p["mes"] > "2026-09-31", "pmm_vl"] *= factor   # 2026-09 = último dato real de la CNE
    p.to_csv(ruta, index=False)


def correr(cwd: Path, *args) -> str:
    r = subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"Falló {' '.join(map(str, args))}:\n{r.stderr[-2000:]}")
    return r.stdout


def leer_libre(salida: str) -> dict:
    """Lee las líneas '2027: libre $… | regulado AT5 $… | ahorro x%'."""
    out = {}
    for anio, lib, reg, ah in re.findall(r"(20\d\d): libre \$([\d.]+) +\| +regulado \S+ \$([\d.]+) +\| +ahorro (-?[\d.]+)%", salida):
        out[anio] = (int(lib.replace(".", "")), int(reg.replace(".", "")), float(ah))
    return out


def leer_hogar(salida: str) -> dict:
    return {a: int(v.replace(".", "")) for a, v in re.findall(r"Total (20\d\d): \$([\d.]+)", salida)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pnp", required=True, type=Path, help="Modelo PNP light 2027-01.xlsx")
    ap.add_argument("--ctx", required=True, type=Path, help="CargoTransmisión1Sem2027_ITD.xlsx")
    ap.add_argument("--escenarios", nargs="+", default=[e for e in ESCENARIOS if "libre" not in e])
    ap.add_argument("--salida", type=Path, default=RAIZ / "datos" / "sensibilidad.csv")
    args = ap.parse_args()

    filas = []
    for nombre in args.escenarios:
        cambio = ESCENARIOS[nombre]
        with tempfile.TemporaryDirectory() as tmp:
            sim = Path(tmp) / "simulador"
            shutil.copytree(RAIZ, sim, ignore=shutil.ignore_patterns("__pycache__", "web"))
            shutil.copytree(PMM_DIR, Path(tmp) / "modelo_pmm" / "resultados")
            # proyectar_pnp.py importa la réplica de indexación de contratos de precios_pnp/src
            shutil.copytree(RAIZ.parent / "precios_pnp" / "src", Path(tmp) / "precios_pnp" / "src",
                            ignore=shutil.ignore_patterns("__pycache__"))
            alterar_supuestos(sim / "datos" / "supuestos_indices_mensual.csv", cambio)
            if "pmm" in cambio:
                alterar_pmm(Path(tmp) / "modelo_pmm" / "resultados" / "pronostico_pmm.csv", cambio["pmm"])
            correr(sim, "src/proyectar_pnp.py", args.pnp.resolve())
            correr(sim, "src/proyectar_transmision.py", args.ctx.resolve())
            fila = {"escenario": nombre}
            for caso, argumentos in CASOS:
                res = leer_libre(correr(sim, "src/precio_libre.py", *argumentos))
                for anio, (lib, reg, ah) in res.items():
                    fila[f"{caso} | regulado {anio}"] = reg
                    fila[f"{caso} | libre {anio}"] = lib
                    fila[f"{caso} | ahorro_% {anio}"] = ah
            for anio, v in leer_hogar(correr(sim, "src/perfiles.py", *HOGAR)).items():
                fila[f"Hogar tipo Enel Santiago | BT1a {anio}"] = v
            filas.append(fila)
            print(f"{nombre}: listo")

    t = pd.DataFrame(filas).set_index("escenario")
    t.to_csv(args.salida)
    cols = [c for c in t.columns if "ahorro_%" in c or "Hogar" in c]
    print("\nAhorro de ser libre (%) y cuenta anual del hogar tipo, por escenario:")
    print(t[cols].to_string())
    print(f"\nDetalle en {args.salida}")


if __name__ == "__main__":
    main()
