# APIs del Coordinador Eléctrico Nacional: qué hay y qué sirve para la memoria

Revisado el 05-11-2026 a partir de la Documentación del Portal del Desarrollador del CEN
(<https://portal.api.coordinador.cl/documentacion>), copiada por Alvaro, y del manual
"Uso de APIs" (<https://portal.api.coordinador.cl/uso-apis>).

## 1. Acceso
- Registro en <https://portal.api.coordinador.cl>. En el menú **Aplicaciones** se ven los planes suscritos.
- **Planes públicos**: quedan "Activo" y se usan de inmediato con `user_key=<clave>` en la URL.
- **Planes restringidos** (operacionales): quedan "Pendiente" hasta que el CEN los aprueba; usan OAuth 2.0
  (POST a `https://security-access-api.coordinador.cl/auth/realms/API-MANAGER/protocol/openid-connect/token`
  con `client_id`, `client_secret`, `grant_type=client_credentials`).
- Límite documentado (doc. SIP 2021): 60 consultas/hora por clave; HTTP 429 al pasarse.

## 2. Servicios revisados

| Servicio (servidor) | ¿Sirve? | Para qué |
|---|---|---|
| **SIP** (`sipub.api.coordinador.cl`) | **Sí, el principal** | Demanda, CMg, transferencias. Público con `user_key`. |
| **Programa Portal Web** (`portalweb.api.coordinador.cl`) | **Sí** | Lista los archivos que publica la web del CEN con enlace de descarga. Es la vía autorizada para "bajar todos los CSV". Auth Bearer. |
| **Planificación** (`planificacion.api.coordinador.cl`) | Sí, de apoyo | Infotécnica: barras, subestaciones con región y comuna. Sirve para pasar de barra a región. |
| **Medidas** (`medidas.api.coordinador.cl`) | Quizás (si es público) | Medidas de medidores por punto de medida: sería la demanda **real** más desagregada (incluye clientes libres). Probablemente restringido. |
| Operaciones (`operacion.api.coordinador.cl`) | No | Reportes OpReal, topología, SSCC. Restringido. |
| Mercados (`mercados.api.coordinador.cl`) | No | Solo para que los coordinados **envíen** pronósticos (POST). |
| Portal de Pagos (`cadena-pagos.api.coordinador.cl`) | No | Facturación y pagos entre coordinados. |

## 3. Recursos de demanda del SIP (vigentes)
Formato: `https://sipub.api.coordinador.cl/<recurso>/v4/findByDate?startDate=AAAA-MM-DD&endDate=AAAA-MM-DD&page=0&user_key=<clave>`
(los parámetros se asumen iguales al ejemplo v3 del manual; confirmar en el detalle de cada endpoint).

| Recurso | Qué es |
|---|---|
| `demanda-real-estimada/v4/findByDate` | **La clave.** Retiros horarios [kWh] por `barra`, `suministrador`, `retiro` y `tipo` (campos: `clave_anio_mes`, `fecha_hora`, `medida_kwh`, `barra`, `suministrador`, `retiro`, `tipo`, `date_control`). Demanda real = retiros = generación bruta − consumos propios − pérdidas de transmisión (estimación). Actualización mensual. Parámetros: `startDate`*, `endDate`*, `page`, `limit`. |
| `demanda-neta/v4/findByDate` | Demanda neta |
| `demanda-programada-pcp/v4/findByDate` | Demanda programada, Programa de Corto Plazo (antes venía por barra) |
| `demanda-programada-pid/v4/findByDate` | Demanda programada, Programa Intradiario |
| `pronosticos-demanda-corto-plazo/v4/findByDate` | Pronóstico de demanda de corto plazo del CEN |
| `pronosticos-demanda-mediano-plazo/v4/findByDate` | Pronóstico de demanda de mediano plazo del CEN |
| `transferencia-economica-nacional/v4/findByDate`, `transferencia-economica-zonal/v4/findByDate` | Transferencias económicas (podrían traer retiros por barra/cliente) |
| `costo-marginal-real/v4/findByDate` | CMg real (para la parte de precios) |
| `demanda-proyectada/v3` y `/v4` | **No vigentes** |
| `/api/v2/recursos/...` (incluye `contratos_de_suministro_vigentes`) | **Retiradas el 31-12-2024** |

## 4. Qué falta saber
1. Los valores de `tipo` en `demanda-real-estimada` (en la prueba aparece "R"; falta confirmar el de libres). Volumen medido: 376.239 filas y 38 consultas para el 01-06-2025; la API no informó cabeceras de límite. `medida_kwh` viene negativo (convención de retiro).
2. Qué planes son públicos (Medidas, Planificación, Portal Web).
3. Región: la API entrega barra; para pasar a región hay que cruzar con Infotécnica (Planificación) o con un listado de subestaciones.

## 5. Alertas
- La antigua API de demanda real (`demandasistemareal`) no trae datos después del 13-05-2026 (issue #262 de *demandcast*).
- Los términos de uso del CEN prohíben el scraping masivo del sitio sin autorización: usamos solo las APIs.

## 6. Fuentes
- Coordinador Eléctrico Nacional (2026). *Portal del Desarrollador: Documentación de APIs* (servicios SIP, Operaciones, Mercados, Medidas, Planificación, Portal de Pagos, Programa Portal Web). Consultado el 05-11-2026. <https://portal.api.coordinador.cl/documentacion>
- Coordinador Eléctrico Nacional (s.f.). *Uso de APIs*. Consultado el 05-11-2026. <https://portal.api.coordinador.cl/uso-apis>
- Coordinador Eléctrico Nacional (2021). *Documentación API Pública Sistema de Información Pública*, v1.1. <https://www.coordinador.cl/wp-content/uploads/2019/01/Uso-Api-SIP-Sistema-Informacion-Publica-v1.1.pdf>
- Coordinador Eléctrico Nacional. *Términos y condiciones*. <https://www.coordinador.cl/terminos-y-condiciones/>
- Open Energy Transition (2026). *CEN: the API of the real demand stopped in May 2026* (issue #262). <https://github.com/open-energy-transition/demandcast/issues/262>
