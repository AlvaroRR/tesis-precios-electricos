"""
Paso 1: descarga un recurso de la API SIP por tramos de fechas, varios tramos en paralelo (--hilos) y guarda cada tramo como
Parquet en datos/crudo/<recurso>/. Si se corta, al volver a correrlo se salta lo ya descargado.

La API pide un rango (startDate-endDate). Por defecto se baja DÍA A DÍA (--tramo 0), porque
demanda-real-estimada trae una fila por hora y por retiro (muchas filas). Con --tramo 1 se baja
de a un mes por archivo. Cada tramo se guarda en Parquet (comprimido, mucho más liviano que CSV).

Ejemplos:
  python src/descargar.py demanda_real_estimada  --desde 2020-01-01 --hasta 2026-10-31
  python src/descargar.py demanda_programada_pcp --desde 2025-01-01 --hasta 2025-12-31 --tramo 0
"""
import argparse
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from cliente_sip import ClienteSIP
from recursos import HOST, RECURSOS

CARPETA_CRUDO = Path(__file__).resolve().parent.parent / "datos" / "crudo"


def tramos(desde, hasta, meses):
    """Divide [desde, hasta] en tramos de `meses` meses (0 = día a día)."""
    d, fin = date.fromisoformat(desde), date.fromisoformat(hasta)
    while d <= fin:
        if meses == 0:
            t = d
        else:
            m = d.month - 1 + meses
            t = date(d.year + m // 12, m % 12 + 1, 1) - timedelta(days=1)
        t = min(t, fin)
        yield d.isoformat(), t.isoformat()
        d = t + timedelta(days=1)


_impresion = threading.Lock()


def bajar_tramo(rec, carpeta, inicio, fin, pausa):
    """Descarga un tramo y lo guarda. Cada hilo usa su propio cliente (su propia conexión)."""
    archivo = carpeta / (f"{inicio}_{fin}.parquet" if inicio else "completo.parquet")
    if archivo.exists():
        return 0  # ya descargado antes
    cliente = ClienteSIP(pausa=pausa)
    df = pd.DataFrame(cliente.obtener_todo(rec["ruta"], inicio, fin, host=rec.get("host", HOST)))
    with _impresion:
        if df.empty:
            # No se guarda: puede ser un mes que el CEN aún no publica; se reintenta en la próxima corrida
            print(f"{archivo.stem}: sin datos todavía (no se guarda)")
        else:
            print(f"{archivo.stem}: {len(df):,} registros ({cliente.consultas} consultas)")
    if not df.empty:
        # Se escribe a un temporal y se renombra: si se corta a mitad, no queda un archivo roto
        tmp = archivo.with_suffix(".tmp")
        df.to_parquet(tmp, index=False)
        tmp.replace(archivo)
    return cliente.consultas


def main():
    p = argparse.ArgumentParser()
    p.add_argument("recurso", choices=RECURSOS.keys())
    p.add_argument("--desde", default="2025-01-01")
    p.add_argument("--hasta", default=date.today().isoformat())
    p.add_argument("--tramo", type=int, default=0, help="Meses por archivo (0 = día a día)")
    p.add_argument("--hilos", type=int, default=4,
                   help="Días que se bajan en paralelo (1 = uno a la vez). Si aparecen errores 429, bájalo.")
    p.add_argument("--pausa", type=float, default=0.2, help="Segundos de espera entre consultas de un hilo")
    args = p.parse_args()

    rec = RECURSOS[args.recurso]
    carpeta = CARPETA_CRUDO / args.recurso
    carpeta.mkdir(parents=True, exist_ok=True)
    lista = list(tramos(args.desde, args.hasta, args.tramo)) if rec["rango"] else [(None, None)]
    print(f"{len(lista)} tramos, {args.hilos} en paralelo...")

    total, pendientes = 0, lista
    # Hasta 3 vueltas: lo que falla en una vuelta se reintenta en la siguiente (tras 5 min)
    for vuelta in range(1, 4):
        fallidos = []
        with ThreadPoolExecutor(max_workers=args.hilos) as ex:
            futuros = {ex.submit(bajar_tramo, rec, carpeta, i, f, args.pausa): (i, f) for i, f in pendientes}
            for fut, tramo in futuros.items():
                try:
                    total += fut.result()
                except Exception as e:  # un día que falla no detiene a los demás
                    print(f"{tramo[0]}: FALLÓ ({e}); se reintentará")
                    fallidos.append(tramo)
        if not fallidos:
            break
        pendientes = fallidos
        if vuelta < 3:
            print(f"Vuelta {vuelta}: {len(fallidos)} tramos fallidos. Espero 5 min y reintento...")
            time.sleep(300)
    print(f"Listo. Consultas usadas: {total}")
    if fallidos:
        print("Quedaron sin bajar:", ", ".join(t[0] for t in fallidos), "-> vuelve a correr el mismo comando.")


if __name__ == "__main__":
    main()
