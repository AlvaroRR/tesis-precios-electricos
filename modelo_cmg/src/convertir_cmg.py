"""
Paso 1 (CMg): convierte los costos marginales reales del Coordinador Eléctrico
Nacional (CEN) a parquet, en dos niveles:

  datos/horario/AAAA_MM.parquet   CMg horario por barra (un archivo por mes)
  datos/cmg_diario.parquet        CMg promedio diario por barra (todo junto)

Fuente: CEN, "Costos marginales reales" publicados mensualmente
(coordinador.cl, Mercados > Costos marginales). Formatos que reconoce:

  A. cmg_AAAA-MM-01_AAAA-MM-DD.xlsm  (sacados de los zip con extraer_cmg.py)
     Hoja "CMG Barras": Mes | Día | Hora (1..24) | Barra | CMg [mills/kWh] | ...
     Desde may-2022 la hoja viene en BLOQUES de 7 columnas puestos lado a lado
     (porque no cabe en el máximo de filas de Excel): aquí se apilan.
  B. cmg_AAAA-MM-01_AAAA-MM-DD.csv   (ene-2023 y jun-2023)
     FECHA;HORA;[MINUTO;]BARRA;CMgR[clp/kWh];CMgR[USD/MWh];TC clp/USD
  C. AAAA_MM_REAL-DEF.tsv            (desde jul-2024, cada 15 min)
     ... BARRA_TRANSF | FECHA | HRA | MIN | CMg[mills/kWh] o CMg[USD/MWh] ...

Unidad que se conserva: mills/kWh = US$/MWh (no depende del dólar).
Hora de salida 0..23 = hora de INICIO del bloque (Hora=1 es 00:00-01:00).
Nov y dic de 2017 traen otro diseño de hoja y se saltan (no se usan en el modelo).

NO modifica los originales (solo los lee). Es reanudable: si
datos/horario/AAAA_MM.parquet ya existe, ese mes se salta.

Uso (desde TESIS\\modelo_cmg):
    py src/convertir_cmg.py --origen "F:\\Descargas\\Cmg extraido v2" "F:\\Descargas\\Cmg Chile"
    py src/convertir_cmg.py --origen "F:\\Descargas\\Cmg extraido v2" --solo cmg_2022-05-01_2022-05-31.xlsm
"""

import argparse
import re
import time
from pathlib import Path

import pandas as pd

SALTAR = {"2017_11", "2017_12"}   # diseño distinto, fuera del período de estudio


def mes_desde_nombre(nombre: str) -> str | None:
    """Devuelve 'AAAA_MM' a partir del nombre del archivo, o None si no calza."""
    m = re.match(r"^cmg_(\d{4})-(\d{2})-01_", nombre, re.I)  # cmg_2018-03-01_2018-03-31.xlsm
    if m:
        return f"{m.group(1)}_{m.group(2)}"
    m = re.match(r"^(\d{4})_(\d{2})_REAL", nombre)          # 2024_07_REAL-DEF.tsv
    if m:
        return f"{m.group(1)}_{m.group(2)}"
    return None


def a_numero(serie: pd.Series) -> pd.Series:
    """Convierte texto a número aceptando coma decimal (ej. '45,3')."""
    if not pd.api.types.is_numeric_dtype(serie):
        serie = serie.astype(str).str.strip().str.replace(",", ".", regex=False)
    return pd.to_numeric(serie, errors="coerce")


def a_fecha(serie: pd.Series) -> pd.Series:
    """Convierte fechas en texto (ISO o dd-mm-aaaa). Parsea solo los valores únicos (rápido)."""
    unicos = pd.Series(serie.unique())
    try:
        conv = pd.to_datetime(unicos, format="ISO8601")
    except (ValueError, TypeError):
        conv = pd.to_datetime(unicos, dayfirst=True, format="mixed")
    return serie.map(dict(zip(unicos, conv.dt.normalize())))


def a_hora(serie: pd.Series) -> pd.Series:
    """Hora como entero 0..23. Acepta '01:00' y la convención 1..24."""
    texto = serie.astype(str).str.strip()
    if texto.str.contains(":").any():
        texto = texto.str.split(":").str[0]
    hora = pd.to_numeric(texto, errors="coerce")
    return hora - 1 if hora.max() == 24 else hora


def horario(df: pd.DataFrame) -> pd.DataFrame:
    """Promedio por barra, fecha y hora (junta los datos de 15 min en la hora)."""
    df = df.dropna(subset=["barra", "fecha", "hora", "cmg"])
    if df.empty:
        raise ValueError("quedaron 0 filas válidas (revisar formato de fecha/hora/número)")
    df["hora"] = df["hora"].astype(int)
    return df.groupby(["barra", "fecha", "hora"], as_index=False)["cmg"].mean()


# ----------------------------------------------------------------- formato A
def leer_excel(ruta: Path) -> pd.DataFrame:
    """Hoja 'CMG Barras'; apila los bloques de columnas que vienen lado a lado."""
    hojas = pd.ExcelFile(ruta, engine="calamine").sheet_names
    hoja = next((h for h in hojas if h.strip().lower() == "cmg barras"), None)
    if hoja is None:
        raise ValueError(f"no encontré la hoja 'CMG Barras' (hojas: {hojas})")
    crudo = pd.read_excel(ruta, sheet_name=hoja, header=None, engine="calamine")

    # Fila del encabezado: la que tiene 'Barra' y una columna en mills
    fila_enc = None
    for i in range(min(15, len(crudo))):
        textos = [str(v).strip().lower() for v in crudo.iloc[i].values]
        if "barra" in textos and any("mills" in t for t in textos):
            fila_enc = i
            break
    if fila_enc is None:
        raise ValueError(f"no encontré el encabezado en la hoja {hoja}")
    enc = [str(v).strip().lower() for v in crudo.iloc[fila_enc].values]
    datos = crudo.iloc[fila_enc + 1:]

    # Cada bloque parte en una columna 'Mes'
    inicios = [j for j, t in enumerate(enc) if t == "mes"]
    bloques = []
    for k, j0 in enumerate(inicios):
        j1 = inicios[k + 1] if k + 1 < len(inicios) else len(enc)
        cols = {t: j for j, t in enumerate(enc[j0:j1], start=j0)}
        j_dia = next(j for t, j in cols.items() if t.startswith("d"))      # "día"
        j_cmg = next(j for t, j in cols.items() if "mills" in t)
        b = datos.iloc[:, [cols["mes"], j_dia, cols["hora"], cols["barra"], j_cmg]]
        b.columns = ["mes", "dia", "hora", "barra", "cmg"]
        bloques.append(b.dropna(subset=["barra"]))
    df = pd.concat(bloques, ignore_index=True)

    mes = pd.to_numeric(df["mes"], errors="coerce")
    dia = pd.to_numeric(df["dia"], errors="coerce")
    df = df[mes.notna() & dia.notna()].copy()
    df["fecha"] = pd.to_datetime(mes[df.index].astype(int).astype(str)
                                 + dia[df.index].astype(int).astype(str).str.zfill(2), format="%Y%m%d")
    df["hora"] = pd.to_numeric(df["hora"], errors="coerce") - 1      # 1..24 -> 0..23
    df["cmg"] = a_numero(df["cmg"])
    df["barra"] = df["barra"].astype(str).str.strip()
    print(f"    ({len(bloques)} bloque(s) de columnas en 'CMG Barras')")
    return horario(df[["barra", "fecha", "hora", "cmg"]])


# ----------------------------------------------------------------- formato B
def leer_csv(ruta: Path) -> pd.DataFrame:
    """CSV separado por ';' (ene y jun 2023). Usa la columna en USD/MWh."""
    df = pd.read_csv(ruta, sep=";", dtype=str, encoding="latin-1")
    df.columns = [c.strip() for c in df.columns]
    col_cmg = next(c for c in df.columns if "usd" in c.lower() or "mills" in c.lower())
    return horario(pd.DataFrame({
        "barra": df["BARRA"].str.strip(),
        "fecha": a_fecha(df["FECHA"].str.strip()),
        "hora": a_hora(df["HORA"]),
        "cmg": a_numero(df[col_cmg]),
    }))


# ----------------------------------------------------------------- formato C
def leer_tsv(ruta: Path) -> pd.DataFrame:
    """TSV cada 15 min. La columna de CMg cambió de nombre en nov-2024 (mills -> USD/MWh)."""
    encabezado = ruta.open(encoding="latin-1").readline().rstrip("\r\n").split("\t")
    col_cmg = next(c for c in encabezado
                   if c.lower().startswith("cmg") and ("mills" in c.lower() or "usd" in c.lower()))
    df = pd.read_csv(ruta, sep="\t", usecols=["BARRA_TRANSF", "FECHA", "HRA", col_cmg],
                     engine="pyarrow")
    return horario(pd.DataFrame({
        "barra": df["BARRA_TRANSF"].astype(str).str.strip(),
        "fecha": pd.to_datetime(df["FECHA"]).dt.normalize(),
        "hora": df["HRA"],
        "cmg": a_numero(df[col_cmg]),
    }))


def leer(ruta: Path) -> pd.DataFrame:
    ext = ruta.suffix.lower()
    if ext == ".tsv":
        return leer_tsv(ruta)
    if ext == ".csv":
        return leer_csv(ruta)
    return leer_excel(ruta)


def barra_progreso(hecho: int, total: int, t_inicio: float, ancho: int = 30) -> str:
    """Barra de texto con % y tiempo restante, estimado según los MB ya procesados."""
    frac = hecho / total if total else 1.0
    llenos = int(ancho * frac)
    transcurrido = time.time() - t_inicio
    restante = transcurrido / frac - transcurrido if frac > 0 else 0
    return (f"[{'#' * llenos}{'.' * (ancho - llenos)}] {frac:6.1%}  "
            f"transcurrido {transcurrido / 60:4.0f} min  falta ~{restante / 60:4.0f} min")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--origen", required=True, nargs="+", type=Path,
                        help="una o más carpetas (la de extraídos y la de los tsv)")
    parser.add_argument("--destino", default=Path("datos"), type=Path)
    parser.add_argument("--solo", help="procesar solo este archivo (para probar)")
    args = parser.parse_args()

    carpeta_h = args.destino / "horario"
    carpeta_h.mkdir(parents=True, exist_ok=True)

    # Un archivo por mes (si un mes aparece dos veces, gana el primero encontrado)
    por_mes: dict[str, Path] = {}
    for carpeta in args.origen:
        for p in sorted(carpeta.iterdir()):
            if p.suffix.lower() not in (".xlsm", ".xlsx", ".csv", ".tsv") or "(1)" in p.name:
                continue
            mes = mes_desde_nombre(p.name)
            if mes and mes not in SALTAR and mes not in por_mes:
                por_mes[mes] = p
    if args.solo:
        por_mes = {m: p for m, p in por_mes.items() if p.name == args.solo}

    pendientes = {m: p for m, p in sorted(por_mes.items())
                  if not (carpeta_h / f"{m}.parquet").exists()}
    total_bytes = sum(p.stat().st_size for p in pendientes.values())
    hecho_bytes, t_inicio = 0, time.time()
    print(f"{len(por_mes)} meses encontrados, {len(pendientes)} por convertir "
          f"({total_bytes / 1e9:.1f} GB)\n")

    for mes, ruta in pendientes.items():
        t0 = time.time()
        try:
            df = leer(ruta)
        except Exception as e:  # un archivo malo no debe botar toda la corrida
            print(f"  ! ERROR en {ruta.name}: {type(e).__name__}: {e}")
            hecho_bytes += ruta.stat().st_size
            continue
        df.to_parquet(carpeta_h / f"{mes}.parquet", index=False)
        print(f"  + {mes}: {df['barra'].nunique()} barras, {df['fecha'].nunique()} días, "
              f"{len(df):,} filas, {time.time() - t0:.0f} s  ({ruta.name})")
        hecho_bytes += ruta.stat().st_size
        print("    " + barra_progreso(hecho_bytes, total_bytes, t_inicio), flush=True)

    # Consolidado diario: promedio de las 24 horas por barra y día
    partes, n_barras = [], {}
    for p in sorted(carpeta_h.glob("*.parquet")):
        h = pd.read_parquet(p)
        n_barras[p.stem] = h["barra"].nunique()
        partes.append(h.groupby(["barra", "fecha"], as_index=False)["cmg"].mean())
    if not partes:
        return
    diario = pd.concat(partes, ignore_index=True)
    diario.to_parquet(args.destino / "cmg_diario.parquet", index=False)
    print(f"\ncmg_diario.parquet: {diario['barra'].nunique()} barras, "
          f"{diario['fecha'].min():%Y-%m-%d} a {diario['fecha'].max():%Y-%m-%d}, {len(diario):,} filas")

    meses = pd.period_range(diario["fecha"].min(), diario["fecha"].max(), freq="M")
    presentes = set(diario["fecha"].dt.to_period("M"))
    faltan = [str(m) for m in meses if m not in presentes]
    print("Meses faltantes:", ", ".join(faltan) if faltan else "ninguno")
    dias = diario.groupby(diario["fecha"].dt.to_period("M"))["fecha"].nunique()
    incompletos = [f"{m} ({n} días)" for m, n in dias.items() if n < m.days_in_month]
    print("Meses incompletos:", ", ".join(incompletos) if incompletos else "ninguno")
    # Meses con muchas menos barras que lo normal = lectura cortada (hay que rehacerlos)
    mediana = pd.Series(n_barras).median()
    pocas = [f"{m} ({n})" for m, n in n_barras.items() if n < 0.8 * mediana]
    print(f"Meses con pocas barras (mediana {mediana:.0f}):", ", ".join(pocas) if pocas else "ninguno")


if __name__ == "__main__":
    main()
