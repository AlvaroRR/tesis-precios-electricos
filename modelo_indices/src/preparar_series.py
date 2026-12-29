"""
Paso 1: arma una tabla mensual única con las series que indexan los contratos
de suministro regulado (combustibles, CPI, IPC y dólar).

Fuente de TODOS los datos: anexos del Informe Técnico Preliminar (ITP) del
Precio de Nudo Promedio enero 2027, Comisión Nacional de Energía (CNE),
Res. Exenta CNE N° 571 del 13-10-2026, carpeta "01 Referencias":

  - 05 Combustibles/01 SEN/2026_08-indices_web_cne.xlsx
        hoja "SERIE INDICES DE PRECIO": diésel, fuel oil N°6, carbón térmico
        eq. 7.000 kcal/kg, gas Henry Hub y crudo Brent (ene-2005 a ago-2026).
        La CNE los publica como "Índices de precios de combustibles".
  - 06 Indices económicos/cpi.xlsx     CPI de EE.UU. (origen: U.S. BLS)
  - 06 Indices económicos/ipc.xlsx     IPC de Chile, columna "IPC Empalmado"
                                       (origen: INE)
  - 06 Indices económicos/dolar mensual.xlsx  dólar observado mensual
                                       (origen: Banco Central de Chile)

Uso (desde la carpeta modelo_indices):
    py src/preparar_series.py --carpeta "..\\precios_pnp\\excel_cne\\01.ITP\\01.ITP\\01 Referencias"
"""

import argparse
from pathlib import Path

import pandas as pd

# Nombres cortos que usaremos en todo el proyecto
COLUMNAS_COMBUSTIBLES = ["diesel", "fuel_oil_6", "carbon", "henry_hub", "brent"]


def leer_combustibles(ruta: Path) -> pd.DataFrame:
    """Lee la hoja de series de combustibles de la CNE (3 filas de encabezado)."""
    df = pd.read_excel(ruta, sheet_name="SERIE INDICES DE PRECIO", header=None, skiprows=3)
    df = df.iloc[:, :6]
    df.columns = ["fecha"] + COLUMNAS_COMBUSTIBLES
    # Las últimas filas son notas al pie: nos quedamos solo con filas que tienen fecha
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    df = df.dropna(subset=["fecha"])
    return df.set_index("fecha").astype(float)


def leer_indice_simple(ruta: Path, columna_origen: str, nombre: str) -> pd.Series:
    """Lee los Excel de dos columnas (Fecha, valor) de la carpeta 06 Indices económicos."""
    df = pd.read_excel(ruta)
    df["Fecha"] = pd.to_datetime(df["Fecha"], errors="coerce")
    serie = df.dropna(subset=["Fecha"]).set_index("Fecha")[columna_origen].astype(float)
    return serie.rename(nombre)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--carpeta", required=True, type=Path,
                        help='Carpeta "01 Referencias" de los anexos del ITP PNP de la CNE')
    parser.add_argument("--salida", default=Path("datos/series_mensuales.csv"), type=Path)
    args = parser.parse_args()

    ref = args.carpeta
    combustibles = leer_combustibles(ref / "05 Combustibles" / "01 SEN" / "2026_08-indices_web_cne.xlsx")
    econ = ref / "06 Indices económicos"
    cpi = leer_indice_simple(econ / "cpi.xlsx", "CPI", "cpi")
    ipc = leer_indice_simple(econ / "ipc.xlsx", "IPC Empalmado", "ipc")
    dolar = leer_indice_simple(econ / "dolar mensual.xlsx", "Tc", "dolar")

    # Unimos por fecha (todas son mensuales, día 1 de cada mes)
    tabla = combustibles.join([cpi, ipc, dolar], how="outer").sort_index()
    tabla.index.name = "fecha"

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(args.salida, float_format="%.4f")

    print(f"Guardado {args.salida} con {len(tabla)} meses")
    print("Rango con datos de cada serie:")
    for col in tabla.columns:
        s = tabla[col].dropna()
        print(f"  {col:<11} {s.index.min():%Y-%m} a {s.index.max():%Y-%m}  ({len(s)} meses)")


if __name__ == "__main__":
    main()
