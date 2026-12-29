# Pauta para justificar dos supuestos (metodología del informe)

Esto es una pauta, no el texto final: la idea es que lo redactes tú con los
resultados de `matriz_correlacion.py`.

## 1. Supuesto de demanda

Qué hay que dejar escrito (confirma con el profesor si se refería a esto):

1. **Por qué la demanda debería explicar el CMg.** El CEN despacha por orden de
   mérito: cuanto más alta es la demanda, más arriba en la curva de oferta se
   ubica la última unidad despachada, y por eso sube el CMg. Cita: Ley General de
   Servicios Eléctricos (DFL 4/2006) y el reglamento de coordinación y operación
   (DS 125/2017), que definen el CMg como el costo de abastecer una unidad
   adicional de demanda.
2. **Por qué se trata como variable exógena (dada).** La demanda depende del
   clima, la actividad económica y el calendario, no del CMg diario (los clientes
   regulados pagan precio de nudo, no CMg). Se usa la demanda real como
   aproximación de su pronóstico, que el CEN publica con error bajo.
3. **Por qué demanda regulada y no total.** Es la que se descargó por barra
   (CEN, «Retiros físicos y valorizados»). Limitación: los clientes libres son
   cerca del 59 % de la energía (junio 2025, API SIP), así que es una aproximación
   parcial.
4. **Evidencia propia.** La matriz de correlación (Pearson y Spearman) entre
   el CMg de las 4 barras y la demanda regulada, 01-2023 a 04-2025. Si la
   correlación sale baja, también es un resultado: con mucho solar el CMg lo
   manda más la hora del día y la hidrología que el nivel de demanda.

## 2. Los datos no son IID

- IID = independientes e idénticamente distribuidos. Muchos métodos de
  validación (k-fold al azar) lo suponen.
- La autocorrelación $\rho(k)=\operatorname{corr}(y_t,y_{t-k})$ del CMg queda muy
  fuera de la banda $\pm 1{,}96/\sqrt{n}$ que tendría una serie IID
  (gráfico `autocorrelacion_cmg.png`).
- Además la distribución cambia en el tiempo (cambio de régimen 2022→2023 por la
  entrada de solar), así que tampoco son idénticamente distribuidos.
- Consecuencia metodológica: se separa por fecha (entrena 2023-2024, prueba
  desde 2025) y se entrena solo con el régimen actual.
