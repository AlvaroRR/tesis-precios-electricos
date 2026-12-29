"""
Extrae de cada zip de CMg del CEN el archivo que trae el COSTO MARGINAL POR
BARRA y lo guarda renombrado con el rango del mes:

    cmg1803_def.zip  ->  cmg_2018-03-01_2018-03-31.xlsm

Versión 2: NO toma el más pesado (muchas veces el más pesado es "Centrales que
marginan por barra"). Elige así:
  1. descarta archivos cuyo nombre sugiere otra cosa (centrales, FPen = factores
     de penalización, homologación);
  2. si quedan varios, revisa el CONTENIDO: un Excel con una hoja cuyo encabezado
     tenga "Barra" y "mills"/"USD", o un CSV/TSV con columnas BARRA y CMg;
  3. si hay un zip dentro del zip, repite lo mismo adentro.

No modifica ni borra los zip originales. Si la salida ya existe, la salta.

Uso (desde TESIS\\modelo_cmg):
    py src/extraer_cmg.py --origen "F:\\Descargas\\Cmg Chile" --destino "F:\\Descargas\\Cmg extraido v2"
"""
import argparse
import calendar
import io
import re
import shutil
import zipfile
from pathlib import Path

DESCARTAR = ("central", "fpen", "factor", "homolog", "penaliz")
EXT_DATOS = (".xlsm", ".xlsx", ".xlsb", ".xls", ".csv", ".tsv", ".txt")


def mes_desde_nombre(nombre: str):
    m = re.match(r"^cmg_?(\d{2})(\d{2})", nombre, re.I)
    return (2000 + int(m.group(1)), int(m.group(2))) if m else None


def parece_cmg_excel(datos: bytes) -> bool:
    """True si alguna hoja tiene en sus primeras 15 filas 'barra' y 'mills' o 'usd'."""
    import openpyxl
    try:
        wb = openpyxl.load_workbook(io.BytesIO(datos), read_only=True)
    except Exception:
        return False
    for ws in wb.worksheets:
        if "central" in ws.title.lower():
            continue
        for fila in ws.iter_rows(max_row=15, values_only=True):
            texto = " ".join(str(v).lower() for v in fila if v is not None)
            if "barra" in texto and ("mills" in texto or "usd" in texto):
                wb.close()
                return True
    wb.close()
    return False


def parece_cmg_texto(cabeza: bytes) -> bool:
    t = cabeza.decode("latin-1").lower()
    return "barra" in t and "cmg" in t


def elegir(z: zipfile.ZipFile):
    """Devuelve (zipfile, ZipInfo) del archivo de CMg, o (None, motivo)."""
    archivos = [i for i in z.infolist() if not i.is_dir()]
    internos = [i for i in archivos if i.filename.lower().endswith(".zip")
                and not any(d in Path(i.filename).name.lower() for d in DESCARTAR)]
    datos = [i for i in archivos if i.filename.lower().endswith(EXT_DATOS)
             and not any(d in Path(i.filename).name.lower() for d in DESCARTAR)]
    if not datos and internos:  # zip dentro del zip
        return elegir(zipfile.ZipFile(io.BytesIO(z.read(internos[0]))))
    if len(datos) == 1:
        return z, datos[0]
    for info in sorted(datos, key=lambda i: i.file_size):  # del más liviano al más pesado
        if info.filename.lower().endswith((".csv", ".tsv", ".txt")):
            with z.open(info) as f:
                if parece_cmg_texto(f.read(3000)):
                    return z, info
        elif parece_cmg_excel(z.read(info)):
            return z, info
    return None, f"ningún archivo parece CMg: {[Path(i.filename).name for i in archivos]}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--origen", required=True, type=Path)
    ap.add_argument("--destino", required=True, type=Path)
    args = ap.parse_args()
    args.destino.mkdir(parents=True, exist_ok=True)

    zips = sorted(p for p in args.origen.glob("*.zip") if "(1)" not in p.name)
    for n, ruta in enumerate(zips, 1):
        mes = mes_desde_nombre(ruta.name)
        if mes is None:
            print(f"[{n}/{len(zips)}] ? salto {ruta.name} (nombre no reconocido)")
            continue
        anio, m = mes
        base = f"cmg_{anio}-{m:02d}-01_{anio}-{m:02d}-{calendar.monthrange(anio, m)[1]:02d}"
        if list(args.destino.glob(base + ".*")):
            print(f"[{n}/{len(zips)}] = {base} ya estaba")
            continue
        with zipfile.ZipFile(ruta) as z:
            z_final, info = elegir(z)
            if z_final is None:
                print(f"[{n}/{len(zips)}] ! {ruta.name}: {info}")
                continue
            salida = args.destino / f"{base}{Path(info.filename).suffix.lower()}"
            tmp = salida.with_name(salida.name + ".tmp")
            with z_final.open(info) as src, open(tmp, "wb") as dst:
                shutil.copyfileobj(src, dst, length=16 * 1024 * 1024)
            tmp.replace(salida)
        print(f"[{n}/{len(zips)}] + {ruta.name} -> {salida.name}  "
              f"({info.file_size / 1e6:.0f} MB, era '{Path(info.filename).name}')")


if __name__ == "__main__":
    main()
