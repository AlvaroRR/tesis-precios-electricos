"""
Paso 2: une todos los archivos descargados de un recurso en UNA sola tabla con pandas
y la guarda en datos/procesado/ como Parquet (y CSV si cabe en Excel).

Para demanda_real_estimada se AGREGA al unir, porque un solo día trae ~376 mil filas
(prueba del 05-11-2026 con el 01-06-2025): cada retiro aparece una vez por cada
suministrador que le vende energía. Se suma sobre los suministradores y queda una fila por
(hora, barra, retiro, tipo). Los archivos crudos diarios no se tocan.

Convención de signo: en los datos del CEN los retiros vienen NEGATIVOS (medida_kwh < 0).
Creamos `demanda_kwh = -medida_kwh` para trabajar la demanda en positivo.

Uso:
  python src/unir_demanda.py demanda_real_estimada
  python src/unir_demanda.py demanda_real_estimada --por barra     # aún más chico: hora x barra
"""
import argparse
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent / "datos"

# Cómo agregar cada nivel de detalle de demanda_real_estimada
NIVELES = {
    "retiro": ["fecha_hora", "barra", "retiro", "tipo"],  # demanda por punto de consumo
    "barra": ["fecha_hora", "barra", "tipo"],             # demanda por barra (libre/regulado)
}


def agregar_demanda(df, por):
    """Suma la demanda sobre los suministradores (y retiros si por='barra')."""
    df = df.copy()
    df["demanda_kwh"] = -pd.to_numeric(df["medida_kwh"], errors="coerce")
    claves = NIVELES[por]
    return (df.groupby(claves, as_index=False)
              .agg(demanda_kwh=("demanda_kwh", "sum"),
                   n_suministradores=("suministrador", "nunique")))


def unir(recurso, por="retiro"):
    carpeta = RAIZ / "crudo" / recurso
    archivos = sorted(carpeta.glob("*.parquet")) + sorted(carpeta.glob("*.csv"))
    if not archivos:
        raise SystemExit(f"No hay archivos en datos/crudo/{recurso}. Corre primero descargar.py")

    es_demanda_real = recurso == "demanda_real_estimada"
    partes = []
    for i, a in enumerate(archivos, 1):
        parte = pd.read_parquet(a) if a.suffix == ".parquet" else pd.read_csv(a)
        if parte.empty:
            continue
        # Se agrega archivo por archivo para no llenar la memoria del PC
        partes.append(agregar_demanda(parte, por) if es_demanda_real else parte)
        print(f"  {i}/{len(archivos)} {a.name}", end="\r")
    df = pd.concat(partes, ignore_index=True).drop_duplicates()

    if "fecha_hora" in df.columns:
        df["fecha_hora"] = pd.to_datetime(df["fecha_hora"])
        df = df.sort_values([c for c in ["fecha_hora", "barra", "retiro"] if c in df.columns])
    elif {"fecha", "hora"}.issubset(df.columns):
        # Convención CEN antigua: hora 1..24 = hora que TERMINA
        df["fecha_hora"] = pd.to_datetime(df["fecha"]) + pd.to_timedelta(
            pd.to_numeric(df["hora"]) - 1, unit="h")
        df = df.sort_values("fecha_hora")

    df["fuente"] = "Coordinador Eléctrico Nacional, API SIP, recurso " + recurso
    salida = RAIZ / "procesado"
    salida.mkdir(parents=True, exist_ok=True)
    nombre = f"{recurso}_por_{por}" if es_demanda_real else recurso
    df.to_parquet(salida / f"{nombre}.parquet", index=False)
    if len(df) < 1_000_000:  # el CSV solo si cabe en Excel
        df.to_csv(salida / f"{nombre}.csv", index=False, encoding="utf-8-sig")
    print(f"\n{nombre}: {len(df):,} filas desde {len(archivos)} archivos -> datos/procesado/{nombre}.parquet")
    return df


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("recurso")
    p.add_argument("--por", default="retiro", choices=NIVELES.keys())
    a = p.parse_args()
    unir(a.recurso, a.por)
