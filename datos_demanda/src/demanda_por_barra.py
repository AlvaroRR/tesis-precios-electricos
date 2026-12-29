"""
Agrega la demanda real estimada del CEN (API SIP, recurso demanda-real-estimada)
por BARRA y TIPO de cliente, con los mismos nombres de barra que los CMg
(ej. "QUILLOTA______220"), para poder cruzar demanda y costo marginal.

Entrada:  datos/crudo/demanda_real_estimada/*.parquet  (de descargar.py)
Salida:   datos/procesado/demanda_barra/AAAA_MM.parquet   horario: barra, fecha, hora, tipo, demanda_MWh
          datos/procesado/demanda_barra_diaria.parquet    diario:  barra, fecha, tipo, demanda_MWh

tipo: R = regulado (distribuidoras), L = libre, L_D = libre en distribución.
medida_kwh viene negativa (retiro), por eso se cambia el signo.
Reanudable: los meses ya agregados se saltan, salvo el último (puede estar incompleto).

Fuente: Coordinador Eléctrico Nacional, API SIP, demanda-real-estimada/v4/findByDate.

Uso (desde TESIS\\datos_demanda):
    py src/demanda_por_barra.py
"""

from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent.parent / "datos"
CRUDO = BASE / "crudo" / "demanda_real_estimada"
SALIDA_H = BASE / "procesado" / "demanda_barra"


def main():
    SALIDA_H.mkdir(parents=True, exist_ok=True)
    archivos = sorted(CRUDO.glob("*.parquet"))
    if not archivos:
        raise SystemExit(f"No hay archivos en {CRUDO}. Corre primero descargar.py")

    # Agrupar los archivos diarios por mes (nombre: AAAA-MM-DD_AAAA-MM-DD.parquet)
    por_mes: dict[str, list[Path]] = {}
    for a in archivos:
        por_mes.setdefault(a.name[:7].replace("-", "_"), []).append(a)
    meses = sorted(por_mes)

    for i, mes in enumerate(meses):
        salida = SALIDA_H / f"{mes}.parquet"
        es_ultimo = i == len(meses) - 1
        if salida.exists() and not es_ultimo:
            continue
        partes = []
        for a in por_mes[mes]:
            df = pd.read_parquet(a, columns=["fecha_hora", "medida_kwh", "barra", "tipo"])
            df["fecha_hora"] = pd.to_datetime(df["fecha_hora"])
            df["tipo"] = df["tipo"].astype(str).str.strip()
            df["demanda_MWh"] = -pd.to_numeric(df["medida_kwh"], errors="coerce") / 1000
            partes.append(df.groupby(["barra", "fecha_hora", "tipo"], as_index=False)["demanda_MWh"].sum())
        h = pd.concat(partes, ignore_index=True)
        h["fecha"] = h["fecha_hora"].dt.normalize()
        h["hora"] = h["fecha_hora"].dt.hour
        h = h[["barra", "fecha", "hora", "tipo", "demanda_MWh"]]
        h.to_parquet(salida, index=False)
        print(f"  + {mes}: {h['barra'].nunique()} barras, {h['fecha'].nunique()} días, "
              f"{h['demanda_MWh'].sum() / 1000:,.0f} GWh")

    diario = pd.concat(
        [pd.read_parquet(p).groupby(["barra", "fecha", "tipo"], as_index=False)["demanda_MWh"].sum()
         for p in sorted(SALIDA_H.glob("*.parquet"))], ignore_index=True)
    diario.to_parquet(BASE / "procesado" / "demanda_barra_diaria.parquet", index=False)
    print(f"\ndemanda_barra_diaria.parquet: {diario['barra'].nunique()} barras, "
          f"{diario['fecha'].min():%Y-%m-%d} a {diario['fecha'].max():%Y-%m-%d}")
    print("Energía por tipo [GWh]:")
    print((diario.groupby("tipo")["demanda_MWh"].sum() / 1000).round(0).to_string())


if __name__ == "__main__":
    main()
