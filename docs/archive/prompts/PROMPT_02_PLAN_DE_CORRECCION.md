# PROMPT 02 — CORRECCIONES Y DECISIONES CONFIRMADAS
## Tech Cyan Desktop Advanced

**Fecha:** 28/11/2026  
**Modo:** Revisión y planificación documental exclusivamente  
**Estado:** Decisiones F-01, F-02 y F-04 confirmadas por el usuario

---

## 1. Alcance y restricciones obligatorias

El trabajo actual consiste exclusivamente en revisar, corregir y consolidar el plan técnico.

Queda prohibido durante esta fase:

- Modificar archivos `.py`, `.spec`, `pyproject.toml` o cualquier otro archivo de implementación.
- Modificar `vendor/document_engine/`.
- Crear, modificar, migrar, reparar, limpiar o eliminar bases de datos.
- Eliminar, renombrar o mover archivos, carpetas, documentos PDF o artefactos existentes.
- Ejecutar pruebas, reconstrucciones de índices, procesos OCR, compilaciones o empaquetados.
- Ejecutar operaciones destructivas, realizar commits o alterar el repositorio.
- Modificar los documentos originales PDF.

No se debe interpretar la confirmación de decisiones técnicas como autorización para implementarlas.

---

## 2. F-01 — Configuración de la ruta SQLite

**Prioridad:** P0  
**Decisión confirmada:** `yes`.

La aplicación debe rechazar explícitamente una configuración de base de datos ausente.

**Orden de resolución confirmado:**

1. Variable de entorno `TCDA_DATABASE_PATH`, cuando esté definida y sea válida.
2. Ruta proporcionada por la configuración válida de la aplicación.
3. Si ninguna fuente proporciona una ruta válida, generar `ConfigurationError`.

**Requisitos confirmados:**

- No utilizar `None` como ruta.
- No convertir `None` en la cadena `"None"`.
- No permitir que SQLite cree accidentalmente una base de datos en una ruta incorrecta.
- No utilizar rutas relativas implícitas.
- Exigir una ruta absoluta válida antes de inicializar el repositorio.
- El repositorio no debe crear directorios automáticamente.
- Distinguir entre configuración ausente, archivo inexistente, archivo inválido y errores de acceso.
- La creación inicial de una base de datos nueva deberá ser una operación explícita y controlada de la aplicación.

**Restricción especial:** el artefacto existente llamado `None`, incluidos sus posibles archivos auxiliares `None-wal` y `None-shm`, permanece intacto. No debe abrirse, repararse, eliminarse, renombrarse ni reutilizarse durante esta fase.

---

## 3. F-02 — Concurrencia y ciclo de vida de conexiones SQLite

**Prioridad:** P0  
**Decisión confirmada:** alternativa B — Unit of Work con conexión independiente por operación lógica.

**Requisitos confirmados:**

- Cada unidad de trabajo abre su propia conexión SQLite.
- La conexión se mantiene durante la operación lógica completa.
- Las operaciones relacionadas que necesiten atomicidad comparten la misma unidad de trabajo.
- Al finalizar, se confirma la transacción cuando corresponde.
- Ante un error, se ejecuta rollback.
- La conexión se cierra siempre, incluso cuando ocurre una excepción.
- Los repositorios reciben o utilizan la conexión asociada a la unidad de trabajo.
- No se deben realizar accesos paralelos no controlados mediante `repo.conn`.
- No se debe utilizar `threading.local()` como sustituto de conexiones independientes por operación.
- No se deben mezclar conexiones persistentes por hilo con el diseño B.

**Configuración de concurrencia confirmada:**

- WAL para facilitar la coexistencia entre lectores y escritores.
- `busy_timeout` para permitir esperas razonables ante contención.
- Configuración coherente de pragmas por conexión.
- Transacciones de escritura breves.
- Coordinación explícita de operaciones que requieran varias escrituras relacionadas.
- Cierre y liberación de recursos al detener la aplicación.

**Limitación técnica confirmada:**

SQLite permite múltiples lectores concurrentes, pero serializa las escrituras. WAL y `busy_timeout` reducen determinados problemas de concurrencia, pero no garantizan la eliminación de todos los errores `database is locked`.

**Verificación de integridad:**

Las verificaciones de integridad no deben ejecutarse indiscriminadamente en cada operación ordinaria. Se reservarán para validaciones y procedimientos de mantenimiento definidos.

---

## 4. F-03 — Contratos entre GUI y DocumentEngineAdapter

**Prioridad:** P0.

La corrección debe partir de los contratos reales de los métodos del adaptador y de los consumidores de la interfaz gráfica.

**Diferencias identificadas:**

| Método | Resultado del adaptador | Expectativa de la GUI que debe verificarse |
|---|---|---|
| `scan_collection` | `files`, `count` | `documents` |
| `search_documents` | `dto` | Estructura de documentos esperada por el consumidor |
| `rebuild_search_index` | `fts_index_rows` | `fts_rebuild` |
| `process_pending_ocr` | `ocr_pages` | `ocr_processed` |
| `ask_document_question` | DTO con respuesta, evidencias, citas y advertencias | Compatibilidad de todos los campos |
| `validate_engine` | Estructura de validación | Compatibilidad completa |

**Criterio de corrección:**

- Preferir adaptar los consumidores GUI cuando el contrato del adaptador sea correcto.
- No modificar el contrato del adaptador sin una justificación técnica documentada.
- Verificar los campos internos de cada elemento, no solamente los nombres de las claves principales.
- Mantener consistencia de tipos, valores vacíos y tratamiento de errores.
- No descartar evidencias, citas, advertencias ni información útil de los DTO.

---

## 5. F-04 — Entradas independientes para GUI y CLI

**Prioridad:** P1  
**Decisión confirmada:** mantener entradas separadas.

**Reglas confirmadas:**

- No asignar la entrada GUI al ejecutable CLI.
- No asumir que `run_app.py` existe.
- No inventar rutas o módulos de entrada.
- Verificar las rutas reales antes de cualquier futura modificación del archivo `.spec`.
- Mantener separados los objetivos de distribución y sus dependencias.
- Documentar explícitamente si ambos componentes se distribuyen juntos o por separado.

**Decisión de empaquetado:** no autoriza modificar ni ejecutar PyInstaller durante esta fase.

---

## 6. Respaldo y operaciones de mantenimiento

Toda futura operación destructiva deberá seguir la política `safe`.

**Procedimiento confirmado:**

1. Identificación de los datos afectados.
2. Respaldo consistente y verificable.
3. Confirmación explícita del usuario.
4. Ejecución controlada sobre datos de trabajo.
5. Validación posterior.
6. Capacidad de restauración ante fallos.

**Bases SQLite en modo WAL:** no se considerará suficiente copiar únicamente el archivo principal mediante `shutil.copy2()`.

**Mecanismo de respaldo:** preferentemente la API de respaldo de SQLite, o un procedimiento coordinado de checkpoint y cierre. El respaldo resultante deberá validarse independientemente antes de autorizar operaciones destructivas.

---

## 7. Criterios de pruebas y validación

**No** se fijará arbitrariamente un total de pruebas de `30/30` o `31/31`.

Antes de establecer el objetivo de QA, se deberá:

- Identificar el inventario real de pruebas.
- Diferenciar pruebas existentes, nuevas y pendientes.
- Identificar pruebas unitarias, integración, concurrencia, GUI y empaquetado.
- Definir cuáles pueden ejecutarse sin afectar datos reales.
- Documentar los requisitos de respaldo y autorización para pruebas sobre colecciones reales.

Los totales deberán derivarse del inventario aprobado y no de una cifra asumida.

---

## 8. Preservación arquitectónica

Las correcciones deberán mantener las decisiones inmutables:

- Ubicación documental: `preserve`.
- Integración del motor: `embedded`.
- Mantenimiento: `safe`.
- Dos bases de datos SQLite independientes.
- PDF originales de solo lectura.
- Arquitectura local-first, sin nube ni sincronización.
- Flujo obligatorio: GUI → servicios → `DocumentEngineAdapter` → motor.
- Prohibido el acceso directo de la GUI a SQL, HTTP o CLI.
- Secretos fuera del código, registros y bases de datos.
- No incorporar embeddings ni modelos locales sin autorización explícita.

---

## 9. Resultado esperado de esta fase

Entregar una versión documental corregida y coherente del PROMPT 02 que:

- Incorpore las decisiones confirmadas F-01, F-02 y F-04.
- Elimine contradicciones técnicas.
- Mantenga los hallazgos F-03 y los demás hallazgos documentados.
- Corrija los criterios de respaldo SQLite y validación.
- Unifique los criterios de pruebas.
- Distinga claramente planificación, autorización e implementación.

**No ejecutar ninguna modificación del proyecto. La implementación requerirá una autorización posterior, explícita y delimitada por fases.**

---

## 10. Consolidación final del plan (resultado de la revisión)

### 10.1. Estado actual del plan

| Área | Estado | Decisión/Confirmación |
|---|---|---|
| F-01 | P0 | **Confirmada** — rechazo explícito de BD ausente; orden de resolución `TCDA_DATABASE_PATH` → config válida → `ConfigurationError`; restricción de no tocar artefacto `None`. |
| F-02 | P0 | **Confirmada** — Alternativa B (Unit of Work, conexión independiente por operación); limitación WAL/busy_timeout documentada. |
| F-03 | P0 | Pendiente implementación; criterios de corrección documentados (preferir adaptar consumidores GUI). |
| F-04 | P1 | **Confirmada** — Mantener entradas separadas GUI/CLI; GUI = `tech_cyan.app:main`; CLI = entrypoint real del motor; no asumir `run_app.py`. |
| Respaldo SQLite | — | `shutil.copy2` insuficiente en WAL; usar API SQLite backup o checkpoint+close; validar backup. |
| Pruebas | — | No fijar 30/30; inventario real primero; diferenciar existentes/nuevas/pendientes; sin datos reales sin autorización. |
| Arquitectura | — | Inmutable: preserve/embedded/safe, dos SQLite, PDF solo lectura, local-first, UI→servicios→adapter→motor, secrets en Credential Manager, sin embeddings sin autorización. |

### 10.2. Contradicciones eliminadas

- **F-01:** de "resolver ruta" a "rechazar explícitamente ausente" con orden y restricciones de artefacto claros.
- **F-02:** de "alternativa B propuesta" a "alternativa B confirmada como diseño objetivo".
- **F-04:** de "Opción B recomendada" a "mantener entradas separadas" (decisión confirmada).
- **Respaldo SQLite:** de ambiguo a procedimiento explícito (API SQLite backup o checkpoint+close; validar backup).

### 10.3. Resto del plan (sin cambios de decisión pendientes de implementación)

- **F-03:** corregir consumidores GUI si el contrato del adaptador es correcto; no modificar contrato sin justificación documentada; verificar campos internos; no descartar información.
- **Fase 9:** orden de implementación propuesto (T-01…T-10) y justificación de dependencias.

---

## 11. Documentación final entregada

El plan técnico debe presentarse al usuario final en español, con esta estructura:

1. Resumen ejecutivo.
2. Decisiones arquitectónicas conservadas.
3. Solución propuesta para F-01.
4. Alternativas y recomendación para F-02.
5. Solución propuesta para F-03.
6. Solución propuesta para F-04.
7. Arquitectura del gestor de trabajos.
8. Plan funcional de la GUI.
9. Seguridad y mantenimiento.
10. Matriz de pruebas.
11. Roadmap de implementación.
12. Archivos afectados por fase.
13. Riesgos y mitigaciones.
14. Decisiones que necesitan autorización.
15. Criterios de cierre.

Y finalizar con:

- **A.** Causas raíz confirmadas.
- **B.** Problemas que aún necesitan reproducción.
- **C.** Lista exacta de archivos que habría que modificar en la siguiente fase.
- **D.** Orden recomendado de implementación.
- **E.** Riesgos y medidas de seguridad.
- **F.** Pruebas necesarias para aprobar cada corrección.
- **G.** Decisiones que requieren autorización del usuario.

---

## 12. Cierre obligatorio de esta fase

No implementar nada.

No modificar archivos.

No limpiar el repositorio.

No generar commits.

No reconstruir ejecutables.

**La implementación requerirá una autorización posterior, explícita y delimitada por fases.**

La prioridad absoluta es recuperar la estabilidad del motor documental sin comprometer los documentos originales, las bases de datos existentes ni las decisiones arquitectónicas de Tech Cyan Desktop Advanced.
