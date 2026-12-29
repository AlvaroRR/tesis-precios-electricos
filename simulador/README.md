# Simulador: pliego BT1a 2027–2028 calculado desde la norma

## Requisitos
- Python 3.10 o superior (en Windows se llama con `py`).
- `py -m pip install -r requirements.txt` (pandas, holidays para feriados de Chile, pyarrow para leer parquet).

## Archivos que deben estar
| Archivo | Qué es | Fuente |
|---|---|---|
| src/supuestos_indices.py | arma la serie mensual de IPC, CPI y dólar a dic-2028 | IPoM sep-2026, EEE dic-2026 (BCCh), SPF (Fed Filadelfia), CNE |
| src/pliego_bt1.py | calcula cada línea del pliego BT1a por mes | Decreto 5T/2024 (IT Res. Ex. CNE 46/2024 rectificada), decretos/ITD PNP, Res. Ex. CNE 312, 719 y 662 de 2026 |
| datos/precios_traspasables_comuna.csv | Pe***, Pe**, Pp*** por empresa y comuna | Decreto 8T/2026 Tabla 16; ITD PNP ene-2027 rectificado |
| datos/fstcd_comuna.csv | factor de sectorización por comuna | IT Decreto 5T/2024, num. 7.7 |
| datos/fetr_comuna.csv | factor de equidad tarifaria por comuna | Decreto 8T/2026 Tabla 18; ITD PNP ene-2027 |
| datos/supuestos_indices_mensual.csv | salida de supuestos_indices.py | — |
| src/formas_desde_cen.py | formas horarias día A/B por tipo de retiro (R, L_D, L) | API SIP CEN, demanda_real_estimada, junio 2025 |
| datos/formas_horarias_cen.csv | salida de formas_desde_cen.py | — |
| src/perfiles.py | reparte las 12 boletas en 8.760 horas por familia (R1, R2, R3, C1, I1) y calcula la cuenta regulada | formas CEN + supuestos declarados |
| datos/mis_boletas.csv | tus 12 boletas: mes (AAAA-MM), kwh | tus boletas (los valores que trae son de ejemplo) |

## Cómo correrlo (PowerShell)
```
cd simulador
py -m pip install -r requirements.txt
py src\supuestos_indices.py
py src\pliego_bt1.py --validar
py src\pliego_bt1.py
py src\pliego_bt1.py --empresa ENEL --comuna "Maipú" --kwh 250
```
- `--validar`: compara el cálculo con el pliego real de Chilquinta (Calle Larga, dic-2026). Las 5 líneas deben dar error cercano a 0 %.
- Sin argumentos: 4 empresas (Chilquinta/Valparaíso, Enel/Santiago, CGE/Rancagua, SAESA/Osorno), 180 kWh. Salida en `datos\pliego_bt1_proyectado.csv`.
- Empresas disponibles: CHILQUINTA, ENEL, CGE, SAESA. La comuna se escribe con tildes y entre comillas si tiene espacios.

## Perfil horario y cuenta con tus boletas
```
py src\formas_desde_cen.py --parquet ..\datos_demanda\datos\procesado\demanda_real_estimada_por_retiro.parquet
py src\perfiles.py --familia R1 --empresa CHILQUINTA --comuna "Valparaíso"
```
La columna `diferencia` debe ser 0 en todos los meses (el perfil respeta cada boleta).

## Cuenta como cliente libre
```
py src\precio_libre.py --familia C1 --barra QUILLOTA______220 --empresa CHILQUINTA --comuna Quillota --cmg-dir ..\modelo_cmg\datos\horario
```
`--cmg-dir` va solo la primera vez por barra: arma el "año tipo" de CMg (últimos 12 meses) y lo guarda en `datos\cmg_anio_tipo_<barra>.csv`. `--escenario contrato` (por defecto) cobra energía+potencia al precio medio de contratos de clientes libres de la CNE (PMM VL, dic-2026: 93,709 $/kWh, serie en `datos\pmm_cne_historico.csv`) indexado por IPC; `--escenario spot` usa el CMg horario y `--margen` agrega USD/MWh sobre el CMg. Ojo: un cliente puede ser libre solo con más de 300 kW, así que las boletas deben ser de ese tamaño.

## Supuestos declarados
- Libre (v1): CMg 2027-2028 = año tipo de los últimos 12 meses; potencia = demanda media 18-22 h días hábiles abr-sep × PNPP de la comuna (proxy del precio de nudo de corto plazo, por verificar); transmisión sin cargo dedicado; sin peaje de distribución; la comparación es contra BT1a solo como referencia.
- Perfiles: 2027 y 2028 repiten el consumo de cada mes calendario de las boletas (sin crecimiento). R1: horas 9-17 de día hábil × 0,6 y wB/wA = 1,15; R2: forma R medida, wB/wA = 1,00; R3: 50 % forma R + 50 % plano 8-23 h, wB/wA = 1,00; C1 y I1: formas y wB/wA medidos (0,771 y 1,031).
- 2S-2027 mantiene PNP, MPC, FETR y transmisión de 1S-2027.
- Desde ene-2028: MPC = 9 $/kWh (Ley 21.667) y componente NT = 5,2 $/kWh (Ley 21.833).
- Solo red aérea (BT_AA). Parámetros del año 2024 del Decreto 5T/2024 (el VAD 2024–2028 aún no se publica).

## Tarifas reguladas no residenciales y peaje de distribución (`tarifas_reguladas.py`)

Calcula la cuenta mensual 2027–2028 en BT2, BT3, BT4.3, BT5, AT2, AT3, AT4.3 y AT5 desde la norma
(Decreto 5T/2024 e informe técnico Res. Ex. CNE 46/2024 rectificada) y desde el perfil horario.
Horas de punta: 18–22 h, lunes a viernes no festivos, abril–septiembre (CNE, estudio de período de
control de punta 2026, sec. 3).

```
py src\tarifas_reguladas.py --familia C1 --empresa CHILQUINTA --comuna Quillota --boletas datos\boletas_ejemplo_comercio.csv
```

`precio_libre.py` ahora suma el **peaje de distribución** oficial (informe técnico "Fijación de Peajes
de Distribución", Res. Ex. CNE 556/2025): cargo fijo CFHS + pérdidas de energía y potencia + VAD de
punta y suministrada + **cargo MPC × r**. `--r-mpc 1` (por defecto) = cliente que migra hoy a libre,
que paga el MPC vía peaje hasta 2035 (Ley 21.472 art. 15); `--r-mpc 0` = libre antiguo.
`--nivel AT|BT|transmision` (por defecto AT). Compara contra la opción regulada más barata para ese
perfil (BT1a si la familia es residencial).

PMM: precio monómico (facturación de energía + potencia / energía), $/kWh sin IVA, referido al punto
de inyección a distribución (DS 86/2012, arts. 2 cc, 68, 69 y 71).

Simplificaciones: demanda de 15 min ≈ demanda horaria; BT2/AT2 contratan su máxima anual;  los 12 meses previos a
2027 se suponen iguales a 2027.

Cargo MPC y componente NT: reajuste semestral por IPC (Ley 21.472 mod. 21.667 y 21.833; ITD PNP
ene-2027): 24,568 (1S-27), 25,08 (2S-27), 9 + NT 5,24 (1S-28), 9,04 + NT 5,32 (2S-28) $/kWh.

## PNP proyectado con la regla del decreto (`proyectar_pnp.py`)

Repite la indexación de contratos (hoja 10 del Modelo PNP light de la CNE, vía
`precios_pnp/src/indexacion.py`) y el promedio por distribuidora (hojas 13 y 15) con los índices
proyectados, para las fijaciones jul-2027, ene-2028 y jul-2028, y pasa a pesos con el dólar
tarifario (≈ dólar de cinco meses antes). Reproduce el PNEP de ene-2027 de la CNE con error 0 en 23
de 24 distribuidoras (SAESA −4,4 %, porque la CNE suma contratos de la hoja 14). Escribe
`datos/factores_pnp_proyectados.csv`, que `pliego_bt1.py` usa automáticamente.

```
py src\proyectar_pnp.py "..\precios_pnp\excel_cne\...\Modelo PNP light 2027-01.xlsx"
```

Supuestos declarados: despacho por contrato = 1S-2027; AR y costos sistémicos constantes en US$;
diésel y fuel oil siguen al Brent; carbón constante (la proyección CNE usa otro marcador).

Familias de perfil: `R`, `C1` e `I1` son formas medidas del CEN sin ajustes. `R1`, `R2`, `R3` quedan
solo como escenarios de sensibilidad.

## Transmisión por tensión y servicio público 2028

- Libre conectado a transmisión (`--nivel transmision`): cargo zonal según la tensión de la barra
  (Res. Ex. CNE 719/2026, Tabla N° 1; p. ej. sistema C: 1,435 $/kWh en 220 kV vs 22,571 en Tx<25).
- Servicio público 2028: CSP FET = máximo legal reajustado por IPC a oct-2027 (regla de la
  Res. Ex. CNE 662/2026, art. 212°-13 LGSE); CSP base 0,911 hasta que exista el presupuesto 2028.
- Pendiente: cargo único de transmisión 2S-2027/2028 desde los anexos del ITD de la Res. 719/2026.

## Transmisión 2S-2027 y 2028 (proyectar_transmision.py)
Reproduce exacto (error 0,000 $/kWh) los cargos de 1S-2027 de la planilla CNE del ITD de la Res. Ex. 719/2026
y proyecta los semestres siguientes con la misma regla: VATT indexado con la fórmula del D. 7T/2022
(pesos IPC/CPI por sistema y nivel desde la valorización por tramo), dólar promedio de 6 meses,
demanda 2027 de la Res. Ex. 102/2026, pagos y exenciones del art. 25 transitorio de 2027 y cuotas de saldos
(nacional y zonales A, C, E, F en 2 semestres; B, D y dedicado en 1).
Supuestos declarados: IT en la misma proporción del VATT; 2028 con la energía y los pagos 25T del mismo semestre
de 2027; saldos nuevos = 0.

    py src\proyectar_transmision.py "..\cargos_tx\00_Publico\Anexo N°4\CargoTransmisión1Sem2027_ITD.xlsx"

Genera datos/cargos_transmision_proyectados.csv, que pliego_bt1.py, tarifas_reguladas.py y precio_libre.py
leen solos (si no existe, usan 1S-2027). Los pesos de indexación ya vienen en datos/pesos_indexacion_vatt.csv
(se recalculan con --pesos "<VATT Zonal 2020-2023_ITD_Sep26.xlsx>").
