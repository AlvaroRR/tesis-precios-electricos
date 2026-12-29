r"""
Serie mensual de supuestos de índices para proyectar el pliego BT1 (dic-2026 -> dic-2028).

Cada valor anual o puntual viene de una fuente oficial (ver FUENTES). Los valores
mensuales se construyen así:
  - IPC y CPI: se parte del último dato real y se crece a la tasa anual esperada,
    repartida en partes iguales por mes (tasa mensual = (1 + tasa anual)^(1/12) - 1).
  - Dólar: interpolación lineal entre el último dato real y las medianas de la
    Encuesta de Expectativas Económicas (EEE) a 11 y 23 meses; constante después.
  - Combustibles: valor anual constante dentro de cada año (escalón), porque las
    fuentes entregan promedios anuales.

Uso:
    py src\supuestos_indices.py            -> datos\supuestos_indices_mensual.csv
"""
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------- datos reales
# Índices de la resolución mensual de la CNE (numeral 7.8, Decreto 5T/2024).
# Res. Ex. CNE 737/2026: índices de nov-2026 (se aplican a las tarifas de ene-2027).
ULTIMO_REAL = {"mes": "2026-11", "IPC": 152.32, "CPI": 336.040, "D": 999.24}

# ---------------------------------------------------------------- supuestos
SUPUESTOS = {
    # Inflación IPC Chile, var. 12 meses a diciembre (EEE dic-2026)
    "ipc_dic": {2027: 0.032, 2028: 0.030},
    # Inflación CPI EE.UU., Q4/Q4 (SPF Fed Filadelfia, Q4-2026)
    "cpi_anual": {2027: 0.024, 2028: 0.023},
    # Dólar observado esperado (EEE dic-2026): 11 meses -> nov-2027, 23 meses -> nov-2028
    "dolar": {"2027-11": 950.0, "2028-11": 920.0},
    # Promedios anuales de combustibles
    "brent": {2027: 79.7, 2028: 74.7},        # IPoM sep-2026, USD/barril
    "wti": {2027: 74.7, 2028: 69.8},          # IPoM sep-2026, USD/barril
    "henry_hub": {2027: 2.91, 2028: 2.91},    # EIA STEO dic-2026 (2028 sin dato: se repite 2027)
    "carbon": {2027: 101.248, 2028: 101.186}, # CNE proyección 2025-2045, USD/t 7.000 kcal/kg
    "gnl": {2027: 7.712, 2028: 7.842},        # CNE proyección 2025-2045, USD/MMBtu
}

FUENTES = {
    "IPC": "Real: Res. Ex. CNE 737/2026. Futuro: Banco Central, Encuesta de Expectativas Económicas dic-2026 (3,2 % dic-2027; 3,0 % dic-2028).",
    "CPI": "Real: Res. Ex. CNE 737/2026. Futuro: Federal Reserve Bank of Philadelphia, Survey of Professional Forecasters Q4-2026 (2,4 % 2027; 2,3 % 2028).",
    "D": "Real: Res. Ex. CNE 737/2026. Futuro: Banco Central, Encuesta de Expectativas Económicas dic-2026 (950 a 11 meses; 920 a 23 meses).",
    "brent": "Banco Central, IPoM septiembre 2026.",
    "wti": "Banco Central, IPoM septiembre 2026.",
    "henry_hub": "EIA, Short-Term Energy Outlook dic-2026 (2028 sin dato).",
    "carbon": "CNE, Informe de proyecciones de precios 2025-2045 (Res. Ex. 334/2025), vía ITP PNCP Res. Ex. 804/2025.",
    "gnl": "CNE, Informe de proyecciones de precios 2025-2045 (Res. Ex. 334/2025), vía ITP PNCP Res. Ex. 804/2025.",
}


def tasa_mensual(tasa_anual):
    """Tasa mensual equivalente a una tasa anual compuesta."""
    return (1 + tasa_anual) ** (1 / 12) - 1


def construir(hasta="2028-12"):
    meses = pd.period_range(ULTIMO_REAL["mes"], hasta, freq="M")
    filas = []
    ipc, cpi = ULTIMO_REAL["IPC"], ULTIMO_REAL["CPI"]

    # puntos del dólar para interpolar
    puntos_d = pd.Series({pd.Period(ULTIMO_REAL["mes"], "M"): ULTIMO_REAL["D"],
                          **{pd.Period(k, "M"): v for k, v in SUPUESTOS["dolar"].items()}})

    for i, m in enumerate(meses):
        if i > 0:
            anio = m.year if m.year in SUPUESTOS["ipc_dic"] else max(SUPUESTOS["ipc_dic"])
            ipc *= 1 + tasa_mensual(SUPUESTOS["ipc_dic"][anio])
            cpi *= 1 + tasa_mensual(SUPUESTOS["cpi_anual"][anio])
        # dólar: interpolación lineal entre puntos; constante después del último
        antes = puntos_d[puntos_d.index <= m]
        despues = puntos_d[puntos_d.index >= m]
        p0, v0 = antes.index[-1], antes.iloc[-1]
        if len(despues) == 0:
            d = v0
        else:
            p1, v1 = despues.index[0], despues.iloc[0]
            n = (p1 - p0).n
            d = v0 if n == 0 else v0 + (v1 - v0) * (m - p0).n / n
        anio_c = min(max(m.year, 2027), 2028)
        filas.append({
            "mes": str(m), "IPC": round(ipc, 3), "CPI": round(cpi, 3), "D": round(d, 2),
            "brent": SUPUESTOS["brent"][anio_c], "wti": SUPUESTOS["wti"][anio_c],
            "henry_hub": SUPUESTOS["henry_hub"][anio_c], "carbon": SUPUESTOS["carbon"][anio_c],
            "gnl": SUPUESTOS["gnl"][anio_c], "tipo": "real" if i == 0 else "supuesto",
        })
    return pd.DataFrame(filas)


if __name__ == "__main__":
    salida = Path(__file__).resolve().parents[1] / "datos"
    salida.mkdir(exist_ok=True)
    df = construir()
    df.to_csv(salida / "supuestos_indices_mensual.csv", index=False)
    pd.Series(FUENTES, name="fuente").rename_axis("variable").to_csv(salida / "fuentes_supuestos.csv")
    print(df.to_string(index=False))
