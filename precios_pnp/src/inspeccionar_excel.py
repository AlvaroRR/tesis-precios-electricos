"""
Inventario de una planilla Excel de la CNE (Precio de Nudo Promedio).

Paso 0 del traspaso a Python: antes de reescribir nada, entender qué tiene
el archivo. Este script recorre el Excel y genera un informe Markdown con:
  - las hojas, su tamaño y cuántas celdas tienen valores o fórmulas,
  - los nombres definidos (rangos con nombre),
  - una muestra de fórmulas por hoja, agrupadas por "patrón",
  - las hojas de las que depende cada hoja (referencias cruzadas),
  - el código de las macros VBA, si el archivo es .xlsm o .xls.

Fuente de los datos: anexos del Informe Técnico Preliminar PNP enero 2027,
Comisión Nacional de Energía (Res. Exenta CNE N° 571/2026).

Uso:
    python src/inspeccionar_excel.py excel_cne/archivo.xlsx
    python src/inspeccionar_excel.py excel_cne/archivo.xlsm --salida inventario_excel.md
"""

import argparse
import re
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.worksheet.formula import ArrayFormula

# Detecta referencias a otras hojas dentro de una fórmula, por ejemplo
# 'Indices CPI'!B4  o  Contratos!C10
PATRON_REF_HOJA = re.compile(r"(?:'([^']+)'|([A-Za-z0-9_\.]+))!")
# Para agrupar fórmulas "iguales salvo la fila": reemplaza números de fila por #
PATRON_FILA = re.compile(r"(\$?[A-Z]{1,3}\$?)\d+")


def patron_formula(formula: str) -> str:
    """Convierte =B5*C5 en =B#*C#, para agrupar fórmulas copiadas hacia abajo."""
    return PATRON_FILA.sub(r"\1#", formula)


def inventariar_hojas(ruta: Path, max_ejemplos: int = 8) -> list[str]:
    """Recorre todas las hojas y devuelve líneas Markdown con el inventario."""
    # data_only=False para leer las fórmulas y no los valores calculados
    libro = load_workbook(ruta, data_only=False, keep_vba=False)
    lineas = [f"# Inventario de `{ruta.name}`\n"]

    # Resumen general de hojas
    lineas.append("## Hojas\n")
    lineas.append("| Hoja | Dimensión | Celdas con valor | Celdas con fórmula | Depende de |")
    lineas.append("|---|---|---|---|---|")

    detalle = []
    for hoja in libro.worksheets:
        n_valores, n_formulas = 0, 0
        patrones = Counter()
        ejemplo_por_patron = {}
        dependencias = set()

        for fila in hoja.iter_rows():
            for celda in fila:
                if celda.value is None:
                    continue
                # Las fórmulas de matriz dinámica (MAP, LAMBDA, FILTER...) vienen
                # como objeto ArrayFormula: su texto está en .text
                texto = celda.value.text if isinstance(celda.value, ArrayFormula) else celda.value
                if isinstance(texto, str) and texto.startswith("="):
                    n_formulas += 1
                    p = patron_formula(texto)
                    patrones[p] += 1
                    ejemplo_por_patron.setdefault(p, celda.coordinate)
                    for con_comillas, sin_comillas in PATRON_REF_HOJA.findall(texto):
                        nombre = con_comillas or sin_comillas
                        if nombre != hoja.title:
                            dependencias.add(nombre)
                else:
                    n_valores += 1

        deps = ", ".join(sorted(dependencias)) or "—"
        lineas.append(
            f"| {hoja.title} | {hoja.dimensions} | {n_valores} | {n_formulas} | {deps} |"
        )

        # Detalle de las fórmulas más repetidas de la hoja
        if patrones:
            detalle.append(f"\n### Hoja `{hoja.title}`: fórmulas más frecuentes\n")
            detalle.append("| Veces | Ejemplo (celda) | Patrón |")
            detalle.append("|---|---|---|")
            for p, veces in patrones.most_common(max_ejemplos):
                # El | rompe tablas Markdown, se escapa
                detalle.append(f"| {veces} | {ejemplo_por_patron[p]} | `{p.replace('|', '¦')}` |")

    # Nombres definidos (rangos con nombre), útiles para entender entradas
    lineas.append("\n## Nombres definidos\n")
    nombres = list(libro.defined_names.items()) if hasattr(libro.defined_names, "items") else []
    if nombres:
        for nombre, definicion in nombres:
            lineas.append(f"- `{nombre}` → `{definicion.attr_text}`")
    else:
        lineas.append("- (no hay)")

    lineas.append("\n## Detalle de fórmulas por hoja")
    lineas.extend(detalle)
    return lineas


def extraer_macros(ruta: Path) -> list[str]:
    """Extrae el código VBA con oletools, si el archivo tiene macros."""
    try:
        from oletools.olevba import VBA_Parser
    except ImportError:
        return ["\n## Macros VBA\n", "- (instala `oletools` para extraer macros)"]

    lineas = ["\n## Macros VBA\n"]
    parser = VBA_Parser(str(ruta))
    if not parser.detect_vba_macros():
        lineas.append("- El archivo no contiene macros VBA.")
        return lineas
    for _, _, nombre_modulo, codigo in parser.extract_macros():
        if codigo.strip():
            lineas.append(f"### Módulo `{nombre_modulo}`\n")
            lineas.append("```vb")
            lineas.append(codigo.strip())
            lineas.append("```\n")
    parser.close()
    return lineas


def main() -> None:
    argumentos = argparse.ArgumentParser(description="Inventario de una planilla Excel de la CNE")
    argumentos.add_argument("excel", type=Path, help="ruta al .xlsx/.xlsm")
    argumentos.add_argument("--salida", type=Path, default=Path("inventario_excel.md"))
    args = argumentos.parse_args()

    if args.excel.suffix.lower() == ".xlsb":
        # openpyxl no lee .xlsb: solo se extraen las macros
        lineas = [f"# Inventario de `{args.excel.name}`\n", "Formato .xlsb: abrir en Excel y guardar como .xlsx para ver fórmulas."]
        lineas.extend(extraer_macros(args.excel))
        args.salida.write_text("\n".join(lineas), encoding="utf-8")
        print(f"Inventario guardado en {args.salida}")
        return
    lineas = inventariar_hojas(args.excel)
    if args.excel.suffix.lower() in {".xlsm", ".xls"}:
        lineas.extend(extraer_macros(args.excel))
    else:
        lineas.append("\n## Macros VBA\n\n- Archivo .xlsx: no puede contener macros.")

    args.salida.write_text("\n".join(lineas), encoding="utf-8")
    print(f"Inventario guardado en {args.salida}")


if __name__ == "__main__":
    main()
