# Base de datos de demanda (Coordinador Eléctrico Nacional)

Descarga datos de demanda y contratos desde la **API pública del SIP del CEN** y los une en
tablas únicas con pandas. Qué ofrece la API y sus límites: ver [API_Coordinador.md](API_Coordinador.md).

## 1. Preparar (una sola vez)
1. Regístrate en <https://portal.api.coordinador.cl>, suscríbete al plan público del SIP y copia tu `user_key` desde el menú "Aplicaciones".
2. En VS Code, abre esta carpeta y en la terminal (PowerShell):
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   copy .env.example .env      # y pega tu user_key dentro de .env
   ```

## 2. Probar que la API responde
```powershell
python src/explorar_api.py --ruta generacion-real/v3/getDailySum   # valida tu clave
python src/explorar_api.py --fecha 2025-06-01                       # prueba todo el catálogo
```
Muestra, para cada recurso, cuántos registros llegan, sus columnas y la respuesta cruda.
Las rutas están en `src/recursos.py` y salen de la Documentación del portal (servicio SIP).

## 3. Descargar
```powershell
python src/descargar.py demanda_real_estimada --desde 2025-01-01 --hasta 2025-01-31
```
`demanda_real_estimada` trae la energía **horaria de cada retiro** (punto de consumo) con su barra,
suministrador y tipo [kWh]; se actualiza cada mes. Son muchas filas, así que:
- se baja **día a día** y cada día queda en `datos/crudo/<recurso>/<inicio>_<fin>.parquet`;
- si se corta, vuelve a correr lo mismo y sigue donde quedó;
- **parte con un mes** y mira cuántas consultas gastó antes de pedir años.

## 4. Unir en una sola tabla
```powershell
python src/unir_demanda.py demanda_real_estimada              # hora x barra x retiro
python src/unir_demanda.py demanda_real_estimada --por barra  # hora x barra (más liviano)
```
Un día trae ~376 mil filas (una por hora, retiro y suministrador; prueba del 01-06-2025, 38 consultas).
Al unir se suma sobre los suministradores y se crea `demanda_kwh = -medida_kwh` (el CEN registra los
retiros con signo negativo). Resultado en `datos/procesado/demanda_real_estimada_por_<nivel>.parquet`.

## 5. Clientes libres y regulados
```powershell
python src/clientes_libres.py
```
Imprime los valores de `tipo` que existen y, por tipo, el número de retiros, la energía total, la energía
promedio por retiro, la demanda media y el factor de carga. Genera `retiros_resumen.csv`,
`clientes_libres.csv` y `resumen_por_tipo.csv` en `datos/procesado/`. Si el código de cliente libre
no es "L", se ajusta `TIPOS_LIBRE` en el script.

## 6. Archivos de la web del CEN (API Programa Portal Web)
Si tienes el plan "Programa Portal Web", pon su token en `PORTALWEB_TOKEN` (.env) y:
```powershell
python src/portal_web.py categorias                                   # qué categorías hay
python src/portal_web.py archivos --categoria "<una categoría>"       # lista los archivos
python src/portal_web.py archivos --categoria "<una categoría>" --descargar
```
Los archivos quedan en `datos/portal_web/<categoría>/`.

## Estructura
```
src/recursos.py         catálogo de endpoints vigentes (único lugar a corregir si cambian)
src/cliente_sip.py      autenticación, paginación y manejo del límite de consultas
src/explorar_api.py     prueba rápida de la API
src/descargar.py        descarga día a día (reanudable)
src/unir_demanda.py     une todo en una tabla con pandas
src/portal_web.py       lista y baja archivos publicados en la web del CEN
src/clientes_libres.py  resumen de clientes libres y regulados
```

## Fuente de los datos
Coordinador Eléctrico Nacional, Sistema de Información Pública (SIP), API pública (servicio SIP, v4).
Catálogo: <https://portal.api.coordinador.cl/documentacion>. Manual: <https://portal.api.coordinador.cl/uso-apis>. Documentación antigua (v2): <https://www.coordinador.cl/wp-content/uploads/2019/01/Uso-Api-SIP-Sistema-Informacion-Publica-v1.1.pdf>.
Cita sugerida en la memoria: *Coordinador Eléctrico Nacional (2026). API pública del Sistema de
Información Pública, recurso <nombre>. Consultado el <fecha>. https://portal.api.coordinador.cl*
