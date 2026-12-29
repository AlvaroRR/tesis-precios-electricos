"""
Diagnóstico (solo lectura): agrupa los archivos de CMg del CEN según su formato
interno (archivos dentro del zip, hojas y fila de encabezado) para adaptar
convertir_cmg.py. No modifica ni descomprime nada en disco.

Uso:  py src/diagnosticar_cmg.py --origen "F:\\Descargas\\Cmg Chile"
"""
import argparse
import io
import re
import zipfile
from collections import defaultdict
from pathlib import Path

import pandas as pd


def norm(nombre: str) -> str:
    """Quita números para que nombres de distintos meses queden iguales."""
    return re.sub(r"\d+", "#", nombre)


def encabezado_texto(fila) -> str:
    return " | ".join(str(v).strip() for v in fila if str(v).strip() not in ("", "nan", "None"))[:160]


def firma_excel(datos, nombre: str) -> list[str]:
    """Lee solo las primeras 12 filas de cada hoja (openpyxl en modo lectura: rápido)."""
    import openpyxl
    out = []
    try:
        fuente = io.BytesIO(datos) if isinstance(datos, bytes) else datos
        wb = openpyxl.load_workbook(fuente, read_only=True, data_only=True)
    except Exception as e:
        return [f"{norm(nombre)}: no se pudo abrir ({e.__class__.__name__})"]
    for ws in wb.worksheets:
        filas = list(ws.iter_rows(max_row=12, values_only=True))
        fila = next((encabezado_texto(r) for r in filas
                     if any("barra" in str(v).lower() for v in r)), "(sin fila con 'barra')")
        out.append(f"{norm(nombre)} / hoja '{norm(ws.title)}': {fila}")
    wb.close()
    return out


def firma_texto(datos: bytes, nombre: str) -> list[str]:
    primera = datos[:2000].decode("latin-1").splitlines()[0]
    return [f"{norm(nombre)}: {primera.replace(chr(9), ' | ')[:160]}"]


def firma_zip(datos: bytes, prof: int = 0) -> list[str]:
    out = []
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        for m in z.namelist():
            low = m.lower()
            if low.endswith(".zip") and prof < 2:
                out += [f"[zip {norm(m)}] " + s for s in firma_zip(z.read(m), prof + 1)]
            elif low.endswith((".xlsm", ".xlsx", ".xlsb", ".xls")):
                out += firma_excel(z.read(m), m)
            elif low.endswith((".tsv", ".csv", ".txt")):
                with z.open(m) as f:
                    out += firma_texto(f.read(2000), m)
            else:
                out.append(f"{norm(m)}: (otro tipo)")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--origen", required=True, type=Path)
    args = ap.parse_args()
    grupos = defaultdict(list)
    for p in sorted(args.origen.iterdir()):
        if "(1)" in p.name or p.suffix.lower() not in (".zip", ".tsv", ".csv", ".xlsm", ".xlsx", ".xls", ".xlsb"):
            continue
        try:
            if p.suffix.lower() in (".tsv", ".csv"):
                with open(p, "rb") as f:
                    firma = firma_texto(f.read(2000), p.name)
            elif p.suffix.lower() != ".zip":
                firma = firma_excel(str(p), p.name)
            else:
                firma = firma_zip(p.read_bytes())
        except Exception as e:
            firma = [f"ERROR {e}"]
        grupos["\n    ".join(firma)].append(p.name)
        print(".", end="", flush=True)
    print("\n")
    for i, (firma, archivos) in enumerate(grupos.items(), 1):
        print(f"FORMATO {i} ({len(archivos)} archivos: {archivos[0]} ... {archivos[-1]})\n    {firma}\n")


if __name__ == "__main__":
    main()
