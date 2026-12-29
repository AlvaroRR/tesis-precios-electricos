r"""
Descarga los pliegos tarifarios mensuales de CGE (clientes regulados).

Fuente: sitio público de CGE, que publica cada mes un PDF con nombre fijo:
  https://www.cge.cl/wp-content/uploads/<AAAA>/<MM>/Tarifas-de-Suministro-Electrico-vigentes-a-partir-del-1-de-<mes>-<AAAA>.pdf
El PDF se sube a veces en la carpeta del mismo mes y a veces en la del mes anterior,
por eso se prueban las dos.

Uso (desde la carpeta pliegos):
    py src\descargar_cge.py --desde 2023-01 --hasta 2026-12

Guarda en datos\crudo\cge\AAAA_MM.pdf y deja un registro en datos\crudo\cge\registro.csv
con lo que encontró y lo que no. Hace una consulta por segundo para no cargar el sitio.
"""
import argparse
import csv
import time
from pathlib import Path

import requests

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
BASE = "https://www.cge.cl/wp-content/uploads/{a}/{m:02d}/Tarifas-de-Suministro-Electrico-vigentes-a-partir-del-1-de-{mes}-{anio}.pdf"


def meses_entre(desde, hasta):
    """Genera (año, mes) desde 'AAAA-MM' hasta 'AAAA-MM', ambos incluidos."""
    a, m = map(int, desde.split("-"))
    a2, m2 = map(int, hasta.split("-"))
    while (a, m) <= (a2, m2):
        yield a, m
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)


def urls_candidatas(anio, mes):
    """URL en la carpeta del mismo mes y en la del mes anterior."""
    nombre = MESES[mes - 1]
    ant = (anio - 1, 12) if mes == 1 else (anio, mes - 1)
    for a, m in [(anio, mes), ant]:
        yield BASE.format(a=a, m=m, mes=nombre, anio=anio)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--desde", default="2023-01")
    p.add_argument("--hasta", default="2026-12")
    p.add_argument("--salida", default="datos/crudo/cge")
    args = p.parse_args()

    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    registro = []
    sesion = requests.Session()
    sesion.headers["User-Agent"] = "Mozilla/5.0 (tesis USACH, descarga de pliegos publicos)"

    for anio, mes in meses_entre(args.desde, args.hasta):
        destino = salida / f"{anio}_{mes:02d}.pdf"
        if destino.exists():
            registro.append((anio, mes, "ya estaba", ""))
            continue
        encontrado = ""
        for url in urls_candidatas(anio, mes):
            time.sleep(1)
            r = sesion.get(url, timeout=60)
            if r.status_code == 200 and r.content[:4] == b"%PDF":
                destino.write_bytes(r.content)
                encontrado = url
                break
        estado = "ok" if encontrado else "no encontrado"
        print(f"{anio}-{mes:02d}: {estado}")
        registro.append((anio, mes, estado, encontrado))

    with open(salida / "registro.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["anio", "mes", "estado", "url"])
        w.writerows(registro)


if __name__ == "__main__":
    main()
