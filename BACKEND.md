# BACKEND.md — Contrato de lógica de aplicación

## 1. Propósito

Definir reglas para mantener y modificar la lógica de negocio, servicios, repositorios, persistencia, configuración e integraciones de la aplicación.

Este documento debe interpretarse junto con `AGENTS.md` y `TESTS.md`. No autoriza cambios fuera de la tarea solicitada.

## 2. Principios

1. Preservar la arquitectura existente.
2. Mantener responsabilidades claramente separadas.
3. Centralizar reglas de negocio.
4. Mantener contratos estables y explícitos.
5. Gestionar errores, advertencias y cancelaciones de forma diferenciada.
6. Evitar dependencias innecesarias.
7. Aislar integraciones externas.
8. Proteger datos y recursos persistentes.

## 3. Inspección previa

Antes de modificar un servicio:

- Identificar todos sus consumidores relevantes.
- Revisar firma, tipos, valores de retorno y excepciones.
- Revisar efectos secundarios y recursos que administra.
- Identificar transacciones, locks, workers y puntos de cancelación.
- Revisar configuración y valores por defecto.
- Localizar pruebas unitarias, de integración y de contrato.
- Inspeccionar cambios locales preexistentes.

No inferir que una función carece de consumidores por no encontrar referencias en el primer archivo inspeccionado.

## 4. Capas y responsabilidades

Respetar las capas reales del proyecto. Como regla general:

- UI: captura de acciones y presentación.
- Servicios/casos de uso: coordinación de operaciones y reglas de aplicación.
- Dominio/modelos: entidades, validaciones y reglas centrales.
- Repositorios: acceso y persistencia.
- Adaptadores: integración con bibliotecas o sistemas externos.

No imponer esta estructura si el proyecto documenta otra, pero mantener la separación de responsabilidades ya adoptada.

La UI no debe contener consultas SQL, llamadas HTTP, operaciones de persistencia ni reglas de negocio cuando exista una capa responsable de ello.

## 5. Contratos y compatibilidad

Antes de cambiar una interfaz pública:

1. Identificar consumidores.
2. Determinar compatibilidad hacia atrás.
3. Revisar tipos y estructura de resultados.
4. Revisar excepciones y semántica de éxito/error.
5. Actualizar pruebas de contrato cuando esté autorizado.
6. Documentar cualquier incompatibilidad.

No renombrar campos, métodos, argumentos o estados por conveniencia local. No cambiar el significado de `success`, `warnings`, `errors`, cancelación o resultados parciales sin analizar todos sus consumidores.

Si el cambio de contrato excede la solicitud, detenerse y pedir autorización.

## 6. Errores, advertencias y resultados

- Diferenciar errores que impiden completar una operación de advertencias posteriores o no bloqueantes.
- No devolver éxito engañoso si el estado persistente no coincide con el resultado comunicado.
- No devolver fallo engañoso cuando una operación ya se confirmó correctamente; utilizar la semántica de advertencia definida por el contrato.
- Mantener resultados estructurados y consistentes.
- No descartar excepciones silenciosamente.
- No registrar secretos ni datos sensibles.

Respetar los tipos de resultado y convenciones existentes en el proyecto.

## 7. Persistencia y transacciones

- Utilizar repositorios o la capa de persistencia existente.
- Evitar SQL en la interfaz.
- Mantener límites transaccionales claros.
- No confundir rollback con restauración desde backup.
- No eliminar respaldos antes de completar las verificaciones exigidas por el contrato.
- Respetar integridad referencial, locks y concurrencia.
- No ejecutar migraciones destructivas sin autorización.
- Usar bases temporales o fixtures en pruebas.
- No probar operaciones destructivas contra datos reales.

Toda operación que pueda modificar o eliminar datos debe tener precondiciones, resultado verificable y tratamiento de fallos coherente con la arquitectura.

## 8. Concurrencia, workers y cancelación

- Reutilizar el mecanismo de concurrencia existente.
- Definir quién crea, señaliza, espera y libera cada worker/recurso.
- No cerrar conexiones o adaptadores mientras sigan en uso.
- Mantener checkpoints fuera de secciones que deban ser atómicas, salvo que el diseño transaccional permita explícitamente otra cosa.
- Diferenciar cancelación previa al commit y cancelación posterior al commit.
- No ignorar timeouts ni resultados de espera.
- Evitar condiciones de carrera y estado global compartido.

Los cambios de ciclo de vida deben acompañarse de pruebas deterministas.

## 9. Integraciones y configuración

- Encapsular dependencias externas.
- Utilizar timeouts y manejo de errores.
- Mantener secretos fuera del código, logs y repositorio.
- Respetar el mecanismo de configuración existente.
- No cambiar proveedores, endpoints o permisos por defecto sin autorización.
- Utilizar mocks/fakes en pruebas.
- No añadir SDK o dependencias sin autorización.

## 10. Rendimiento y recursos

Evaluar cuando sea pertinente:

- Consultas repetidas o ineficientes.
- Uso de memoria.
- Ciclo de vida de conexiones.
- Cierre de archivos y recursos.
- Operaciones bloqueantes.
- Reintentos y timeouts.
- Cancelación.
- Logs excesivos.

No introducir optimizaciones especulativas que aumenten complejidad o cambien semántica.

## 11. Pruebas backend

Consultar `TESTS.md`. Según el cambio, validar:

- Casos válidos e inválidos.
- Contratos.
- Excepciones.
- Persistencia.
- Transacciones y rollback.
- Restauración, si aplica.
- Concurrencia y cancelación.
- Integraciones simuladas.
- Compatibilidad con consumidores existentes.

## 12. Criterios de aceptación

Una modificación backend se acepta cuando:

- La regla de negocio funciona como se especificó.
- Los contratos se mantienen o su cambio fue autorizado.
- Errores, advertencias y cancelaciones tienen semántica correcta.
- Persistencia e integridad están protegidas.
- Recursos se liberan correctamente.
- No hay efectos secundarios no previstos.
- Las pruebas aplicables se ejecutaron con evidencia.

## 13. Fuera de alcance sin autorización

- Cambios de esquema o migraciones destructivas.
- Sustitución de repositorios o motores de persistencia.
- Cambios de contratos públicos.
- Nuevas dependencias.
- Cambios de proveedor o integración externa.
- Reestructuración general de servicios.
- Operaciones contra datos reales para pruebas.
