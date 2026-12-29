r"""
Formas horarias base (día hábil A y día no hábil B) desde los retiros horarios del CEN.

Entrada : TESIS\datos_demanda\datos\procesado\demanda_real_estimada_por_retiro.parquet
          (API SIP del Coordinador Eléctrico Nacional, recurso demanda_real_estimada, junio 2025,
           agregado por hora x barra x retiro con datos_demanda\src\unir_demanda.py)
Salida  : datos\formas_horarias_cen.csv  (tipo_cen, tipo_dia, hora, fraccion, wB_wA)

  tipo_cen R   = retiros de distribuidoras para clientes regulados
  tipo_cen L_D = clientes libres conectados en redes de distribución (comercio, industria mediana)
  tipo_cen L   = clientes libres conectados en transmisión (gran industria, minería)

fraccion = parte de la energía de un día típico que cae en cada hora (suma 1 por tipo de día).
wB_wA    = energía media de un día no hábil / energía media de un día hábil.

Uso:
    py src\formas_desde_cen.py --parquet ..\datos_demanda\datos\procesado\demanda_real_estimada_por_retiro.parquet
"""
import argparse
from pathlib import Path

import holidays
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]


def formas(parquet):
    d = pd.read_parquet(parquet, columns=["fecha_hora", "tipo", "demanda_kwh"])
    d = d[d.demanda_kwh > 0]                       # se descartan filas negativas (inyecciones netas)
    g = d.groupby(["fecha_hora", "tipo"]).demanda_kwh.sum().unstack()
    dia = g.index.normalize()
    feriados = holidays.Chile(years=sorted(set(dia.year)))
    habil = (dia.dayofweek < 5) & ~pd.Series(dia.date).isin(feriados).to_numpy()
    g["tipo_dia"] = ["A" if h else "B" for h in habil]
    g["hora"] = g.index.hour
    g["dia"] = dia
    filas = []
    for t in ["R", "L_D", "L"]:
        perfil = g.groupby(["tipo_dia", "hora"])[t].mean()
        diario = g.groupby(["dia", "tipo_dia"])[t].sum().groupby("tipo_dia").mean()
        for (td, h), v in perfil.items():
            filas.append({"tipo_cen": t, "tipo_dia": td, "hora": h,
                          "fraccion": v / perfil[td].sum(), "wB_wA": diario["B"] / diario["A"]})
    return pd.DataFrame(filas)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--parquet", required=True)
    args = p.parse_args()
    f = formas(args.parquet)
    salida = RAIZ / "datos" / "formas_horarias_cen.csv"
    f.round(6).to_csv(salida, index=False)
    print(f.groupby("tipo_cen").wB_wA.first().round(3).to_string())
    print(f"Guardado en {salida}")


if __name__ == "__main__":
    main()
