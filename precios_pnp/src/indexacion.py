"""
Paso 1 del cálculo del Precio de Nudo Promedio (PNP): indexación de contratos.

Replica la hoja "10. Index PNLP" del "Modelo PNP light 2027-01.xlsx" de la
Comisión Nacional de Energía (anexos del ITP PNP enero 2027, Res. Exenta
CNE N° 571/2026), sin depender de Excel.

Para cada contrato c:

    Polinomio E = Σ_i  aporte_i · I_i(t_ref − rezago_i) / I_i(base_i)
    Polinomio P = I_P(t_ref − rezago_P) / I_P(base_P)

    PNELP indexado = Polinomio E · PNELP base + CS      [US$/MWh]
    PNPLP indexado = Polinomio P · PNPLP base           [US$/kW-mes]

donde I_i son índices (Carbón, Brent, GNL, CPI, ...) en promedio móvil
(hoja "2. Indices") y CS es el costo sistémico promedio (hoja "8. CS"),
que solo se suma a las licitaciones que lo traspasan (2023/01 y 2025/01).

Uso:
    python src/indexacion.py "ruta/al/Modelo PNP light 2027-01.xlsx"
"""

import argparse
from pathlib import Path

import pandas as pd

# Licitaciones cuyos contratos suman el costo sistémico (CS) al precio de energía.
# Se deduce de la hoja "10. Index PNLP": solo estas tienen CS > 0.
LICITACIONES_CON_CS = ("2023/01", "2025/01")

# Hasta 5 índices de energía (E0..E4) y 1 de potencia (P1) por contrato
TERMINOS_ENERGIA = ["E0", "E1", "E2", "E3", "E4"]


def leer_entradas(ruta_excel: Path) -> dict:
    """Lee del Excel de la CNE solo las entradas del paso 1 (no los resultados)."""
    ref = pd.read_excel(ruta_excel, sheet_name="1. Ref", header=None, usecols="A:B", nrows=6)
    fecha_ref = pd.Timestamp(ref.iloc[0, 1])  # "Index PNLP": fecha de indexación

    indices = pd.read_excel(ruta_excel, sheet_name="2. Indices")
    indices = indices.dropna(subset=["Fecha"]).set_index("Fecha")

    costos_sistemicos = pd.read_excel(ruta_excel, sheet_name="8. CS")

    # Datos de cada contrato: columnas A:AA (precio base, índices, rezagos, aportes,
    # fecha base y valores base de los índices)
    contratos = pd.read_excel(ruta_excel, sheet_name="10. Index PNLP", usecols="A:AA")
    contratos.columns = (
        ["Contrato", "PNELP_base", "PNPLP_base"]
        + [f"Indice_{t}" for t in TERMINOS_ENERGIA] + ["Indice_P1"]
        + [f"Rezago_{t}" for t in TERMINOS_ENERGIA] + ["Rezago_P1"]
        + [f"Aporte_{t}" for t in TERMINOS_ENERGIA] + ["Fecha_base"]
        + [f"Base_{t}" for t in TERMINOS_ENERGIA] + ["Base_P1"]
    )
    return {"fecha_ref": fecha_ref, "indices": indices,
            "costos_sistemicos": costos_sistemicos, "contratos": contratos}


def valor_indice(indices: pd.DataFrame, nombre, fecha: pd.Timestamp, rezago) -> float:
    """Valor del índice `nombre` en el mes `fecha` menos `rezago` meses (0 si no aplica)."""
    if nombre in (0, "0", None) or pd.isna(nombre):
        return 0.0
    mes = fecha - pd.DateOffset(months=int(rezago))
    return float(indices.loc[mes, nombre])


def indice_base(indices, c, termino) -> float:
    """
    Valor base del índice de un contrato.

    Se usa el valor base declarado del contrato (viene de las bases de licitación y
    puede tener más decimales que la serie publicada; por ejemplo, Carbón 111,047 en
    vez de 111,05 en sic 2013/03_2_e-cl_bs3). Si no está declarado, se busca en la
    serie de índices en la fecha base menos el rezago, como hace el Excel.
    """
    declarado = c.get(f"Base_{termino}", 0)
    if pd.notna(declarado) and declarado != 0:
        return float(declarado)
    return valor_indice(indices, c[f"Indice_{termino}"], pd.Timestamp(c["Fecha_base"]), c[f"Rezago_{termino}"])


def indexar_contratos(entradas: dict) -> pd.DataFrame:
    """Calcula los polinomios y precios indexados de todos los contratos."""
    fecha_ref = entradas["fecha_ref"]
    indices = entradas["indices"]
    cs_promedio = entradas["costos_sistemicos"]["Costo Sistémico Total"].mean()

    filas = []
    for _, c in entradas["contratos"].iterrows():
        # Polinomio de energía: suma ponderada de razones índice actual / índice base
        polinomio_e = 0.0
        for t in TERMINOS_ENERGIA:
            base = indice_base(indices, c, t)
            actual = valor_indice(indices, c[f"Indice_{t}"], fecha_ref, c[f"Rezago_{t}"])
            if base != 0:  # equivale al IFERROR(...,0) del Excel
                polinomio_e += c[f"Aporte_{t}"] * actual / base

        # Polinomio de potencia: un solo índice (CPI)
        base_p = indice_base(indices, c, "P1")
        actual_p = valor_indice(indices, c["Indice_P1"], fecha_ref, c["Rezago_P1"])
        polinomio_p = actual_p / base_p if base_p != 0 else 0.0

        cs = cs_promedio if str(c["Contrato"]).startswith(LICITACIONES_CON_CS) else 0.0

        filas.append({
            "Contrato": c["Contrato"],
            "Polinomio_E": polinomio_e,
            "Polinomio_P": polinomio_p,
            "CS": cs,
            "PNELP_indexado": polinomio_e * c["PNELP_base"] + cs,
            "PNPLP_indexado": polinomio_p * c["PNPLP_base"],
        })
    return pd.DataFrame(filas)


def validar_contra_excel(resultado: pd.DataFrame, ruta_excel: Path, tolerancia=1e-6) -> pd.DataFrame:
    """Compara con las columnas calculadas por la CNE en la hoja '10. Index PNLP'."""
    excel = pd.read_excel(ruta_excel, sheet_name="10. Index PNLP")
    comparacion = pd.DataFrame({
        "Contrato": resultado["Contrato"],
        "PNELP_python": resultado["PNELP_indexado"],
        "PNELP_excel": excel.iloc[:, 36],   # columna AK
        "PNPLP_python": resultado["PNPLP_indexado"],
        "PNPLP_excel": excel.iloc[:, 37],   # columna AL
    })
    comparacion["dif_E"] = (comparacion["PNELP_python"] - comparacion["PNELP_excel"]).abs()
    comparacion["dif_P"] = (comparacion["PNPLP_python"] - comparacion["PNPLP_excel"]).abs()
    comparacion["ok"] = (comparacion["dif_E"] < tolerancia) & (comparacion["dif_P"] < tolerancia)
    return comparacion


def main() -> None:
    argumentos = argparse.ArgumentParser(description="Indexación de contratos PNP (paso 1)")
    argumentos.add_argument("excel", type=Path, help="Modelo PNP light de la CNE (.xlsx)")
    argumentos.add_argument("--salida", type=Path, default=Path("resultados/indexacion.csv"))
    args = argumentos.parse_args()

    entradas = leer_entradas(args.excel)
    resultado = indexar_contratos(entradas)
    comparacion = validar_contra_excel(resultado, args.excel)

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    resultado.to_csv(args.salida, index=False, encoding="utf-8-sig")

    n_ok = int(comparacion["ok"].sum())
    print(f"Fecha de indexación: {entradas['fecha_ref']:%Y-%m-%d}")
    print(f"Contratos que coinciden con el Excel de la CNE: {n_ok} de {len(comparacion)}")
    print(f"Diferencia máxima energía: {comparacion['dif_E'].max():.2e} US$/MWh")
    print(f"Diferencia máxima potencia: {comparacion['dif_P'].max():.2e} US$/kW-mes")
    if n_ok < len(comparacion):
        print(comparacion.loc[~comparacion["ok"]].to_string(index=False))
    print(f"Resultados guardados en {args.salida}")


if __name__ == "__main__":
    main()
