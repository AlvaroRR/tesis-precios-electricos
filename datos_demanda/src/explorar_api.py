"""
Paso 0: prueba rápida de la API. Pide un día de cada recurso del catálogo y muestra
cuántos registros llegan, qué columnas trae y la forma del JSON. Gasta ~10 consultas
(o más si un día trae varias páginas).

Usos:
  python src/explorar_api.py                                           # todo el catálogo
  python src/explorar_api.py --ruta generacion-real/v3/getDailySum     # valida tu clave
  python src/explorar_api.py --ruta demanda-real-estimada/v4/findByDate
"""
import argparse
import builtins
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from cliente_sip import ClienteSIP
from recursos import HOST, RECURSOS


# Todo lo que se imprime queda también en datos/log_explorar.txt (para revisarlo después)
LOG = Path(__file__).resolve().parent.parent / "datos" / "log_explorar.txt"
LOG.parent.mkdir(parents=True, exist_ok=True)
_print = builtins.print


def print(*args, **kwargs):  # noqa: A001  (reemplaza print para copiar al log)
    _print(*args, **kwargs, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        _print(*args, **{k: v for k, v in kwargs.items() if k != "file"}, file=f)


def probar(cliente, nombre, ruta, rango, fecha, host=HOST):
    print(f"\n=== {nombre}  ({ruta})")
    try:
        regs = cliente.obtener_todo(ruta, fecha if rango else None, fecha, host=host)
        df = pd.DataFrame(regs)
        print(f"  OK: {len(df)} registros; columnas: {list(df.columns)}")
        print(df.head(3).to_string())
        # Mostramos la respuesta cruda para conocer su forma (paginación, nombres)
        print("  Respuesta cruda:", json.dumps(cliente.ultima_respuesta, ensure_ascii=False)[:400])
    except Exception as e:  # cualquier error (red, clave, formato) queda registrado
        print(f"  NO RESPONDE: {type(e).__name__}: {e}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fecha", default="2025-06-01", help="Día de prueba AAAA-MM-DD")
    p.add_argument("--ruta", help="Probar solo esta ruta (p. ej. demanda-neta/v4/findByDate)")
    args = p.parse_args()

    print(f"\n##### {datetime.now():%Y-%m-%d %H:%M}  Python {sys.version.split()[0]}  #####")
    print("Consultando la API (puede tardar hasta 2 minutos por consulta)...")
    try:
        cliente = ClienteSIP()
    except RuntimeError as e:
        print("ERROR:", e)
        return
    if args.ruta:
        probar(cliente, args.ruta, args.ruta, "findByDate" in args.ruta, args.fecha)
    else:
        for nombre, rec in RECURSOS.items():
            probar(cliente, nombre, rec["ruta"], rec["rango"], args.fecha, rec.get("host", HOST))
    print(f"\nConsultas usadas: {cliente.consultas}")
    limites = {k: v for k, v in cliente.ultimas_cabeceras.items() if "rate" in k.lower() or "limit" in k.lower()}
    print("Cabeceras de límite de uso:", limites or "no informadas")


if __name__ == "__main__":
    main()
