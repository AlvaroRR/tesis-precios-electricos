# Precio de Nudo Promedio (PNP): fuente, cálculo y cómo traspasar el Excel a Python

*Versión 0.3, 09-11-2026. Documento de trabajo para la memoria de título (A. Rivas, USACH).*
*Estado: versión revisada con el Excel real de los anexos del ITP PNP enero 2027.*

---

## 1. Qué es el PNP y dónde lo publica la CNE

El **Precio de Nudo Promedio (PNP)** es el precio al que las distribuidoras traspasan a sus clientes regulados la energía y potencia que compran a los generadores mediante contratos de licitación. Lo fija semestralmente el Ministerio de Energía por decreto, previo informe técnico de la Comisión Nacional de Energía (CNE), según el art. 158 de la Ley General de Servicios Eléctricos (DFL 4/2006).

Cada semestre el proceso tiene estas etapas:

1. **Informe Técnico Preliminar (ITP)**, con observaciones de las empresas (5 días hábiles).
2. **Informe Técnico Definitivo (ITD)**, a veces con una **rectificación**.
3. **Decreto tarifario** (por ejemplo, DS 8T/2026 para el PNP julio 2026).

### Fuente oficial

- Página de fijaciones 2027: <https://www.cne.cl/tarificacion/electrica/precio-nudo-promedio/fijaciones-2027/>
- Página de fijaciones 2026: <https://www.cne.cl/tarificacion/electrica/precio-nudo-promedio/fijaciones-2026/>

### Documentos más recientes (proceso PNP primer semestre 2027)

| Documento | Fecha | Enlace |
|---|---|---|
| Res. Exenta CNE N° 571 (aprueba el ITP) | 13-10-2026 | [PDF](https://www.cne.cl/wp-content/uploads/2026/10/Resolucion-Exenta-571_13-10-2026.pdf) |
| Informe Técnico Preliminar PNP enero 2027 | oct-2026 | [PDF](https://www.cne.cl/wp-content/uploads/2026/10/ITP-PNP-enero-2027-vCNE091026.pdf) |
| **Anexos del ITP (aquí están las planillas Excel)** | oct-2026 | Carpeta SharePoint de la CNE, enlazada en la tabla de anexos de la Res. 571 (p. 6) y en la sección "Anexos" de la página de fijaciones 2027 |

El ITD del PNP enero 2027 todavía no aparece publicado (al 09-11-2026). Para el último proceso **cerrado** (PNP julio 2026): ITD rectificado en [Res. Ex. 286/2026](https://www.cne.cl/wp-content/uploads/2026/06/Rex__CNE_N_286-2026__aprueba_rect_ITD_PNP_2026-2.pdf), [informe](https://www.cne.cl/wp-content/uploads/2026/06/2026.06-ITD-PNP-julio-2026.pdf) y [DS 8T/2026](https://www.cne.cl/wp-content/uploads/2026/09/DS-8T-de-2026-PNP-2026-2.pdf).

> **Ojo:** los Excel no están como archivo directo en cne.cl. Están en la carpeta de "Anexos" (SharePoint/OneDrive de la CNE). Hay que abrirla en el navegador y descargar.

---

## 2. Cómo se calcula (según el ITP PNP enero 2027 y su Excel de cálculo)

Resumen de los capítulos que importan para el cálculo (números de página del ITP):

| Cap. | Contenido | Pág. |
|---|---|---|
| 3 | Precios de nudo de largo plazo (PNLP) por contrato | 9 |
| 4 | Fórmulas de indexación de contratos y valores de índices | 10 |
| 5 | Leyes 21.472, 21.667, 21.833 (estabilización, saldos, cargo MPC, **proyección de saldos**) | 28 |
| 6 | Precios de nudo de corto plazo | 77 |
| 7 | PNP a nivel de generación (PNEP energía, PNPP potencia) por concesionaria | 78 |
| 8 | Precios de nudo promedio | 84 |
| 11 | Precios a traspasar a clientes regulados | 90 |
| 12 | Equidad tarifaria residencial (art. 191) | 96 |
| Anexo 1 | Fórmulas de indexación de cada licitación | 142 |
| Anexo 2 | Valores de índices actualizados | 150 |
| Anexos 3 a 6 | Saldos, diferencias de facturación y retraso, saldo final por contrato/suministrador | 152 |

### 2.1 Paso 1: indexar el precio de cada contrato

Cada contrato tiene un precio base ofertado: $P^{E}_{base}$ en US\$/MWh (energía) y $P^{P}_{base}$ en US\$/kW-mes (potencia). Se actualiza con el **polinomio de indexación** de su licitación (hoja `10. Index PNLP` del Excel):

$$
\Pi^{E}_{c} = \sum_{i=0}^{4} a_{i,c}\,\frac{I_{i,c}\!\left(t_{ref} - r_{i,c}\right)}{I_{i,c}\!\left(t_{0,c} - r_{i,c}\right)}, \qquad
\Pi^{P}_{c} = \frac{I_{P,c}\!\left(t_{ref} - r_{P,c}\right)}{I_{P,c}\!\left(t_{0,c} - r_{P,c}\right)}
$$

$$
P^{E}_{idx,c} = \Pi^{E}_{c}\cdot P^{E}_{base,c} + CS_c, \qquad P^{P}_{idx,c} = \Pi^{P}_{c}\cdot P^{P}_{base,c}
$$

donde:

- $I_{i,c}$: índice que usa el contrato (Carbón, Brent, GNL, Diésel, Fuel N°6 o CPI de EE.UU.), casi siempre como promedio móvil (`CPI_6m`, `Brent_6m`, `Carbon_6m`, `GNL_4m`…, hoja `2. Indices`).
- $a_{i,c}$: ponderador ("aporte") de cada índice, con $\sum_i a_{i,c} = 1$.
- $r_{i,c}$: rezago en meses; $t_0$: fecha base de la oferta; $t_{ref}$ = 01-10-2026 (fecha de indexación del ITP).
- $CS_c$: costos sistémicos (solo para las licitaciones recientes que los traspasan; hoja `8. CS`).

**Ejemplo real** (contrato `chl 2010/01_endesa_bs1`): $a$ = 0,15 Carbón + 0,15 Brent + 0,70 CPI, todos con 3 meses de rezago; base mar-2011. $\Pi^{E} = 1{,}4046$ y $P^{E}_{idx} = 1{,}4046 \times 90{,}95 = 127{,}75$ US\$/MWh.

El cargo equivalente de transmisión ($CET$) se indexa igual, con CPI (hoja `11. Index CET`).

### 2.2 Paso 2: llevar el precio al punto de compra (factores de modulación)

Hoja `13. DC`, una fila por contrato × punto de compra (16.482 filas):

$$
P^{E}_{compra} = \frac{FME_{pc}}{FME_{po}}\left(P^{E}_{idx} - CET_{idx}\right), \qquad
P^{P}_{compra} = \frac{FMP_{pc}}{FMP_{po}}\,P^{P}_{idx}
$$

con $FME$, $FMP$ los factores de modulación de energía y potencia en el punto de oferta (po) y de compra (pc). Para contratos de bases anteriores a 2013 se usan los factores del decreto de la licitación; para el resto, los del PNCP vigente (DS 16T/2026).

### 2.3 Paso 3: repartir la demanda entre contratos

La demanda proyectada de cada distribuidora en cada punto de compra y mes, $D_{d,b,m}$ (hojas `6. PD` y `7. Resumen PD`, a partir de la previsión de demanda de la CNE y los factores de referenciación del Coordinador), se reparte a prorrata de la energía adjudicada $E^{adj}_c$ de cada contrato:

$$
Q_{c,m} = D_{d,b,m}\cdot\frac{E^{adj}_c}{\sum_{c' \in (d,b)} E^{adj}_{c'}}
$$

### 2.4 Paso 4: precio promedio por distribuidora (PNEP y PNPP)

Hoja `15. PNP`. Se suman las compras de los 6 meses del semestre:

$$
PNEP_d = \frac{\sum_{c,m} Q_{c,m}\,P^{E}_{compra,c}}{\sum_{c,m} Q_{c,m}}\;[\text{US\$/MWh}], \qquad
PNPP_d = \frac{\sum_{c,m} Q_{c,m}\,P^{P}_{compra,c}}{\sum_{c,m} Q_{c,m}}\;[\text{US\$/kW-mes}]
$$

Comprobado: Chilquinta, 118.377.293 US\$ / 1.280.473 MWh = **92,448 US\$/MWh**, igual al Excel.

### 2.5 Paso 5: ajustes y recargos (art. 157 LGSE)

Ninguna distribuidora puede quedar más de 5 % sobre el promedio del sistema $\overline{PNEP}$ (ponderado por energía; ITP: 97,888 US\$/MWh):

- Si $PNEP_d > 1{,}05\,\overline{PNEP}$ → **ajuste**: $A_d = PNEP_d - 1{,}05\,\overline{PNEP}$ (baja hasta el tope).
- Si no → **recargo** $R_d = \min\left(1{,}05\,\overline{PNEP} - PNEP_d,\; R^{*}\right)$, donde $R^{*}$ es un recargo común elegido para que lo recaudado compense lo ajustado: $\sum_d R_d Q_d = \sum_d A_d Q_d$.
- Edelaysén y Edelmag (sistemas medianos) se mantienen sin ajuste ni recargo.

$$
PNEP^{AR}_d = PNEP_d + R_d - A_d
$$

En el ITP enero 2027, $R^{*}$ = 2,040 US\$/MWh y todos los ajustados quedan en 102,78 US\$/MWh.

### 2.6 Paso 6: pasar a pesos y sumar cargos

Con el dólar tarifario $TC$ = **916,21 \$/US\$** (hoja `1. Ref`):

$$
PNEP_d\,[\$/\text{kWh}] = \frac{\text{round}(PNEP_d,3)\cdot TC}{1000}, \qquad PNPP_d\,[\$/\text{kW-mes}] = \text{round}(PNPP_d,2)\cdot TC
$$

Después se suman los cargos únicos por kWh (hoja `16. CUE`: balance de distribuidoras, diferencias de facturación, descuentos SSR, etc.) y, por último, los factores de referenciación por sistema de transmisión zonal (hojas `17. Zonas Lx` y `18. PNP STx`), que dan el precio a traspasar por distribuidora y zona.

### 2.7 ¿Y la "proyección a futuro"?

Hay dos cosas en los anexos que miran hacia adelante:

1. **Energía contratada por año 2026-2050** (hoja `9. Contratos`) más la **previsión de demanda 2025-2045** de la CNE. Con eso y una proyección de índices se puede simular el PNP de semestres futuros con este mismo modelo. Esto es justo lo que conecta con tus modelos de ML.
2. **Proyección del cargo MPC y de los saldos** (ITP sección 5.6), en `02 Modelos\08 MPC` (`Proyeccion_Cargo_NT.py` y `Proyección recaudación cargo NT.xlsx`).

---

## 3. Estructura del Excel

### 3.1 Qué trae la carpeta de anexos (01.ITP, ~4 GB)

| Carpeta | Contenido | ¿Nos sirve? |
|---|---|---|
| `01 Referencias` | Datos de entrada: contratos, índices (CPI, combustibles, dólar), previsión de demanda, factores del Coordinador, PNCP | Sí, son las entradas |
| `02 Modelos\01 PNP` | **El modelo PNP**: Excel original (.xlsb), Excel "light" (.xlsx) y **versión Python de la CNE** | **Sí, es el núcleo** |
| `02 Modelos\02 a 10` | Sistemas medianos, diferencias de facturación, SSR, equidad tarifaria, RGL, MPC, saldos PEC, Ley 21.833 | Solo como referencia |
| `03 Balance Dx` | Balance de compras y recaudación de distribuidoras | No por ahora |
| `04 Salidas` | Entradas procesadas (EFAC, costos marginales, factores) | Puede servir para validar |
| `05 Tablas` | Tablas del informe y Anexos 3 a 6 | Sí, para validar resultados |

### 3.2 Modelo PNP light 2027-01.xlsx (18 hojas, sin macros)

Es la versión "nueva" del modelo, hecha con **fórmulas de matriz dinámica** de Excel 365 (`MAP`, `LAMBDA`, `LET`, `XLOOKUP`, `FILTER`): una sola fórmula calcula una columna entera. Por eso tiene pocas fórmulas (≈ 250) aunque mueve 800 mil celdas.

| Hoja | Rol | Qué hace | Depende de |
|---|---|---|---|
| `1. Ref` | Entrada | Fechas (indexación 01-10-2026, período 01-01-2027), dólar 916,21 y **fuente de cada hoja** | — |
| `2. Indices` | Entrada | Índices mensuales desde 2009 (Diésel, Fuel6, Carbón, GNL, Brent, CPI) y sus promedios móviles | — |
| `3. PNCP` | Entrada | Precios de nudo de corto plazo y factores de modulación por barra | 1 |
| `4. FM Licitacion` | Entrada | Factores de modulación de los decretos de cada licitación antigua | — |
| `5. FR` | Entrada | Factores de referenciación de demanda (Coordinador) | — |
| `6. PD` / `7. Resumen PD` | Cálculo | Demanda proyectada por distribuidora, barra y mes | 5 |
| `8. CS` | Entrada | Costos sistémicos mensuales | — |
| `9. Contratos` | Entrada | 4.229 contratos con energía adjudicada por año 2026-2050 | — |
| `10. Index PNLP` | **Cálculo (paso 1)** | Polinomios de indexación de 88 contratos | 1, 2, 8 |
| `11. Index CET` | Cálculo | Indexación del CET | 1, 2 |
| `12. SSMM` | Entrada | Precios de sistemas medianos | 1 |
| `13. DC` | **Cálculo (pasos 2-3)** | Despacho de contratos: modulación, reparto de demanda y compras en US\$ | 1, 3, 4, 7, 9, 10, 11 |
| `14. DC Otros` | Cálculo | Mandatos, traspasos de excedentes y SSMM | 3, 6, 7, 11, 12, 13 |
| `15. PNP` | **Salida (pasos 4-6)** | PNEP/PNPP por distribuidora, ajustes y recargos, paso a pesos | 1, 13, 14, 16 |
| `16. CUE` | Entrada/Cálculo | Cargos únicos por kWh | 1, 6 |
| `17. Zonas Lx` | Cálculo | Precios por zona CGE | 6, 15 |
| `18. PNP STx` | **Salida final** | Precio a traspasar por distribuidora y sistema zonal | 1, 5, 15, 16, 17 |

El inventario completo de fórmulas está en [inventario_modelo_pnp_light.md](inventario_modelo_pnp_light.md).

### 3.3 Modelo PNP enero 2027.xlsb (original, 39 hojas, con 1 macro)

Es la versión antigua, más pesada. Tiene **una sola macro VBA** (`Sub PNP()`): un ciclo que llama al **Solver** de Excel (Simplex LP) para encontrar el recargo común $R^{*}$ del paso 5, quitando del cálculo las distribuidoras que superan el 5 %, hasta que ninguna quede sobre el tope. En el Excel light esa macro se reemplazó por una fórmula cerrada (celda `15. PNP!J32`), así que **no hace falta traducir VBA**.

### 3.4 Modelo Python de la CNE (`01 Python\Modelo PNP`)

`main.py` llama a un módulo por paso, en el mismo orden del Excel:

| Archivo | Paso | Qué hace |
|---|---|---|
| `datos_entrada.py`, `incializador.py` | — | Lee fechas y dólar |
| `stx.py` | — | Factores de referenciación y pérdidas |
| `calculo_indices.py` | 1 | Promedios móviles de índices (Diésel 3m, GNL 4m/6m, Brent 6m, Carbón 6m, CPI 4m/6m/9m), redondeando como Excel |
| `indexar_contratos.py` + `Indexadorc.py` | 1 | Polinomios de indexación por contrato |
| `procesar_pncp.py`, `CET.py` | 2 | Factores de modulación PNCP e indexación del CET |
| `PDemanda_v2.py` | 3 | Demanda proyectada |
| `dc_full_vz.py`, `dc_mandato_pncp.py`, `dc_te.py` | 2-3 | Despacho de contratos, mandatos y traspasos de excedentes |
| `PNP_full_v202101.py` | 4-5 | PNEP/PNPP y ajustes y recargos (usa `scipy.optimize.fsolve` en vez del Solver) |
| `PNP_STX.py`, `Generar_Tablas.py` | 6 | Precios por sistema zonal y tablas del informe |

**Limitaciones para usarlo directo:** depende de `xlwings` (necesita Excel instalado y abierto en Windows) y escribe los resultados en hojas de un libro Excel; además importa `pyodbc` (base de datos interna), tiene rutas de la CNE en `config.py` y la mitad de `main.py` está comentada (se corre por partes). Sirve como referencia, pero no es reproducible tal cual.

---

## 4. Cómo traspasarlo a Python (propuesta actualizada)

**Cambio importante:** la CNE ya publica su propio modelo en Python (`02 Modelos\01 PNP\01 Python\Modelo PNP`: `main.py`, `Indexadorc.py`, `PNP_full_v202101.py`, etc., con sus entradas en `Inputs - Modelo PNP\Data`). No hay que partir de cero.

Propuesta: hacer una **versión propia, simplificada y documentada** del núcleo (pasos 1 a 6), que:

1. Lea las entradas del Excel light (más ordenado que las del modelo Python de la CNE).
2. Implemente cada paso como una función corta, comentada y con su fórmula de la sección 2.
3. **Se valide contra la hoja `15. PNP`** (PNEP por distribuidora, diferencia < 0,01 %).
4. Permita cambiar los índices futuros para simular escenarios (conexión con LSTM/GRU).

El modelo Python de la CNE se usa como referencia para resolver dudas, y se cita en la memoria.

| Paso | Qué | Resultado |
|---|---|---|
| ✓ 0 | Inventario del Excel | `inventario_modelo_pnp_light.md` |
| ✓ 1 | Leer el modelo Python de la CNE y anotar qué hace cada archivo | Sección 3.4 |
| ✓ 2 | `src/indexacion.py`: paso 1, validado contra `10. Index PNLP` | **88 de 88 contratos idénticos al Excel** |
| 3 | `despacho.py`: pasos 2 y 3, validado contra `13. DC` | |
| 4 | `pnp.py`: pasos 4 a 6, validado contra `15. PNP` | PNP por distribuidora |
| 5 | Escenarios con índices proyectados | Conecta con los modelos de ML |

## Referencias

- Comisión Nacional de Energía (2026). *Informe Técnico Preliminar para la fijación de Precios de Nudo Promedio del Sistema Eléctrico Nacional, primer semestre de 2027*. Aprobado por Res. Exenta CNE N° 571, 13 de octubre de 2026. <https://www.cne.cl/wp-content/uploads/2026/10/ITP-PNP-enero-2027-vCNE091026.pdf>
- Comisión Nacional de Energía (2026). *Resolución Exenta N° 571*. <https://www.cne.cl/wp-content/uploads/2026/10/Resolucion-Exenta-571_13-10-2026.pdf>
- Comisión Nacional de Energía (2026). *Informe Técnico Definitivo PNP julio 2026*, rectificado por Res. Exenta N° 286, 5 de junio de 2026. <https://www.cne.cl/wp-content/uploads/2026/06/2026.06-ITD-PNP-julio-2026.pdf>
- Ministerio de Energía (2026). *Decreto N° 8T, fija precios de nudo promedio segundo semestre 2026*. <https://www.cne.cl/wp-content/uploads/2026/09/DS-8T-de-2026-PNP-2026-2.pdf>
- Comisión Nacional de Energía (2026). *Modelo PNP light 2027-01.xlsx* y *Modelo PNP enero 2027.xlsb*, anexos del ITP PNP enero 2027 (carpeta `01.ITP\02 Modelos\01 PNP`).
- Ministerio de Minería (2006). *DFL N° 4, Ley General de Servicios Eléctricos*, arts. 157, 158 y 191.
