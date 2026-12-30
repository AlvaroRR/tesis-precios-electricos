# Propuesta de modelo predictivo de precios para clientes libres y regulados del mercado eléctrico chileno utilizando técnicas de Machine Learning

Código del Trabajo de Titulación de **Álvaro Alonso Rivas Reinoso**, Ingeniería Civil en Electricidad,
Departamento de Ingeniería Eléctrica, Universidad de Santiago de Chile (USACH), 2026.
Profesor guía: Christian Fernández Campusano.

El trabajo responde si vale la pena predecir precios de energía con Machine Learning para decidir
entre ser cliente **libre** o **regulado**. Se pronostica el costo marginal (CMg) del Coordinador
Eléctrico Nacional y el precio medio de mercado de los contratos de clientes libres (PMM, CNE) con
persistencia, Ridge, MLP, LSTM, GRU y CNN 1D, y luego un simulador calcula la cuenta 2027–2028 de
cada tipo de cliente desde la normativa tarifaria.

## Estructura

| Carpeta | Qué hace | Datos de entrada (fuente) |
|---|---|---|
| [`datos_demanda/`](datos_demanda) | Descarga la demanda y los contratos desde la API pública del SIP | Coordinador Eléctrico Nacional (CEN), API SIP |
| [`barras/`](barras) | Barra del SEN más cercana a la comuna del cliente | KMZ del SEN, CEN (v49, feb-2026) |
| [`modelo_cmg/`](modelo_cmg) | Convierte el CMg real y entrena/valida los modelos (h = 1 y 7 días, validación rodante, Diebold-Mariano, matriz de correlación) | CEN, Costos Marginales Reales |
| [`modelo_indices/`](modelo_indices) | Pronóstico de índices de indexación (combustibles, CPI, IPC, dólar) | Anexos ITP PNP ene-2027, CNE (Res. Ex. 571/2026) |
| [`modelo_pmm/`](modelo_pmm) | Pronóstico del precio de contrato de clientes libres (PMM VL) | CNE, Precio Medio de Mercado |
| [`precios_pnp/`](precios_pnp) | Indexación de contratos y explicación del Precio de Nudo Promedio | Anexos ITP PNP ene-2027, CNE |
| [`pliegos/`](pliegos) | Descarga de pliegos tarifarios históricos | Distribuidoras (CGE y otras) |
| [`simulador/`](simulador) | Cuenta regulada (BT1, BT2–AT5) y libre (contrato o spot), sensibilidad y datos de la plataforma web | Decreto 5T/2024, decretos e ITD PNP, CNE y CEN |
| [`simulador/web/`](simulador/web) | Plataforma web (HTML estático que lee `datos.json`) | Salida de `simulador/src/exportar_web.py` |

Cada carpeta tiene su propio `README.md` con los pasos para correrla y la fuente de cada dato.

## Cómo correrlo

Requiere Python 3.10 o superior. En Windows (PowerShell):

```powershell
git clone https://github.com/AlvaroRR/tesis-precios-electricos
cd tesis-precios-electricos
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
```

Orden sugerido:

1. `datos_demanda/`: crear el archivo `.env` a partir de `.env.example` con tu `user_key` del
   portal <https://portal.api.coordinador.cl> y descargar la demanda.
2. `modelo_cmg/`: descargar los CMg reales desde coordinador.cl, convertirlos (`convertir_cmg.py`) y
   entrenar (`entrenar_cmg.py`, `validacion_rodante.py`, `diebold_mariano.py`).
3. `modelo_indices/` y `modelo_pmm/`: corren directo con los CSV incluidos.
4. `simulador/`: `supuestos_indices.py`, `pliego_bt1.py`, `perfiles.py`, `tarifas_reguladas.py`,
   `precio_libre.py`, `sensibilidad.py` y `exportar_web.py`.
5. Plataforma web: `cd simulador/web` y `py -m http.server`, luego abrir <http://localhost:8000>.

## Qué datos están y cuáles no

- **Incluidos**: los CSV chicos que usan los scripts (series mensuales CNE, PMM histórico, factores
  por comuna, perfiles horarios, escenarios) y los resultados que se citan en la tesis.
- **No incluidos** (pesan varios GB y se regeneran con los scripts): la base de datos de demanda del
  SIP, los CMg horarios en parquet, los Excel/zip originales del CEN y de la CNE, y los PDF de pliegos
  y decretos. Las rutas están ignoradas en `.gitignore`.

## Fuentes principales

- Coordinador Eléctrico Nacional. *Costos marginales reales* y *API SIP*. <https://www.coordinador.cl>
- Comisión Nacional de Energía. *Informe Técnico Preliminar del Precio de Nudo Promedio, enero 2027* (Res. Exenta CNE N° 571, 13-10-2026). <https://www.cne.cl>
- Comisión Nacional de Energía. *Precio Medio de Mercado* (publicación 07-12-2026). <https://www.cne.cl>
- Ministerio de Energía. Decreto 5T/2024, fórmulas tarifarias de distribución.

## Licencia

Código bajo licencia MIT (ver [LICENSE](LICENSE)). Los datos públicos pertenecen a sus fuentes (CEN y CNE).
