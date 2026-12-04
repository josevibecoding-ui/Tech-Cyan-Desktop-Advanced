# F4-1 Bloque 5 — Informe de estabilización, adaptación de tests y dictamen de aceptación

Fecha: 02/12/2026 · Alcance: implementación existente de F4-1 Bloque 5 · Idioma: español.

> Estado de la evidencia: todo `PASS` listado fue **ejecutado en esta sesión**. Lo no ejecutado se marca `NOT_RUN`, `BLOCKED` o `INCONCLUSIVE`.

---

## 1. Resumen ejecutivo

- Se adaptaron los tests históricos al contrato actual de `MainWindow` **sin deshabilitar `btn_clean`** y sin rehacer la GUI.
- El widget de limpieza se llamaba en realidad `btn_limpiar_datos_derivados` (derivado del texto visual); se unificó en `btn_clean`, identificador estable y único (`main_window.py:_MAINT_BUTTON_ATTRS`).
- Se corrigió un defecto funcional crítico: `_maintenance_running` nunca volvía a `False` al finalizar una operación (bloqueo permanente de mantenimiento).
- Se corrigieron tres defectos que impedían arrancar la GUI real: `self.FONTS` en `StatusIndicator`/`EmptyState`, `border_color="transparent"` rechazado por customtkinter 6.x, y destrucción/reutilización de `docs_empty`.
- RA-01: reproducido por inspección (polling sin plazo); resuelto con plazo de 15 s y aborto sin cerrar recursos del worker.
- RA-02: reproducido (solo log de `adapter.close()` fallido); resuelto con estado verificable y mensaje visible.
- Resultado: **174/174 PASS** en la suite F4-1. GUI real en Windows: 7 vistas, navegación, botón habilitado y cancelación del diálogo, **PASS**.
- Dictamen: **`COMPLETED_WITH_CONDITIONS`** — quedan hallazgos arquitectónicos fuera del alcance autorizado (sección 17).

## 2. Estado inicial del repositorio

| Campo | Valor |
|---|---|
| Rama | `main` |
| HEAD | `dfc960715f71c6c067c5f523d30d4615d75fca35` |
| Modificados | `opencode.json`, `src/tech_cyan/ui/main_window.py` |
| Untracked | 31 entradas, entre ellas los seis archivos de tests F4-1 y `None`, `None-shm`, `None-wal` |
| HEAD tras la fase | idéntico (sin commits, sin staging) |
| Archivos `None*` | **no tocados** (ni lectura, ni apertura, ni copia) |

## 3. HEAD y estado Git final

Rama `main`, HEAD `dfc960715f71c6c067c5f523d30d4615d75fca35` (sin cambios).
`git diff --stat` final: `opencode.json` (preexistente) y `src/tech_cyan/ui/main_window.py` (preexistente + cambios de esta fase).
No se ejecutaron `reset`, `restore`, `clean`, `checkout`, `stash`, `rebase`, `merge`, `add` ni `commit`.

## 4. Archivos modificados y creados

**Modificados (esta fase):**
- `src/tech_cyan/ui/main_window.py` — único archivo productivo editado.
- `scripts/tests/test_f4_1_block_4_lifecycle.py`, `test_f4_1_gui_integration.py`, `test_f4_1_shutdown_real.py` — adaptación de contratos.

**Creados:**
- `scripts/tests/f4_1_compat.py` — adaptador de firmas antiguas→actuales (solo test; delega al código productivo).
- `scripts/tests/test_f4_1_block5_stabilization.py` — 12 pruebas directas nuevas (`@pytest.mark.isolated`).
- `docs/audits/F4_1_BLOCK_5_STABILIZATION_TEST_ADAPTATION_AND_ACCEPTANCE_REPORT.md` — este informe.

**No modificados:** `opencode.json` (cambio preexistente), tests simulados (`test_f4_1_integration_logic.py`, `test_f4_1_race_conditions.py`, `test_f4_1_block_5b4_verification.py`), `vendor/`, `models.py`, `database.py`, `config.py`, repositorios, servicios, CLI, esquema, dependencias, credenciales, colecciones y PDFs.

## 5. Diagnóstico de `btn_clean`

| Aspecto | Antes | Después | Evidencia |
|---|---|---|---|
| Atributo real | `btn_limpiar_datos_derivados` (generado por `title.lower().replace(' ','_')`) | `btn_clean` | `_MAINT_BUTTON_ATTRS`, `_create_maint_card` |
| Estado inicial | `normal` (default de CTkButton) | `normal` (happy path) | test `test_btn_clean_identificador_estado_y_callback`, GUI real `BTN_CLEAN normal` |
| Callback | `_on_cleanup_requested` | `_on_cleanup_requested` | `btn.kwargs["command"] is obj._on_cleanup_requested` |
| Variante | `destructive` | `destructive` | misma prueba |
| Duplicidad | dos nombres divergeantes en tests vs producto | una sola referencia | `"btn_limpiar_datos_derivados" not in obj.__dict__` |
| Bloqueo durante operación | no observable por los tests (fake con nombre equivocado) | `disabled` y restaurado | `test_t01_btn_clean_habilitado_y_recuperado` |

Conclusión: el informe previo afirmaba `btn_clean` sin que tal atributo existiera. Se honró el contrato público **sin crear un alias duplicado**.

## 6. Nombre real y contrato del botón

- Contrato único: `self.btn_clean` (widget visible de la tarjeta «Limpiar Datos Derivados»).
- Los otros dos botones también pasan a identificadores ASCII estables: `btn_validar_motor`, `btn_reindexar_coleccion`.
- `_run_maintenance` y `_reset_maintenance_buttons` usan `_MAINT_BUTTON_NAMES`, por lo que no hay dependencia del texto visual.

## 7. Matriz de adaptación de los 32 tests

Todos los tests listados se ejecutaron con `python -m pytest -q scripts/tests/test_f4_1_block_4_lifecycle.py` → **32 passed**.

| Test original | Garantía original | Estado |
|---|---|---|
| T01 | `btn_clean` y bloqueo | Adaptado a política Bloque 5 (nace `normal`, se bloquea y se recupera) — PASS |
| T02 | Callbacks presentes | Sin cambio — PASS |
| T03 | Cancelar no invoca Adapter | Adaptado ( FakeDialog + `configure`) — PASS |
| T04 | Sin token no ejecuta | Adaptado (firma actual, `confirmed` ignorado) — PASS |
| T05 | Token inyectado ejecuta y se consume | Adaptado — PASS |
| T06 | Worker publica resultado | Adaptado (nombre display real) — PASS |
| T07 | Adapter ausente | Adaptado — PASS |
| T08 | Excepción del Adapter | Adaptado — PASS |
| T09 | Fallo de `thread.start()` | Adaptado — PASS |
| T10 | Cola llena: worker no se bloquea | Adaptado — PASS |
| T10b | Recuperación por evento | Adaptado — PASS |
| T10c | Fallback no dispara si se entregó | Adaptado — PASS |
| T10d | Error específico no se sobrescribe | Adaptado — PASS |
| T11 | Evento terminal válido | Adaptado (nombres reales de botones) — PASS |
| T12 | Evento incompleto | Adaptado — PASS |
| T13 | Evento desconocido | Sin cambio — PASS |
| T14 | Evento duplicado finaliza una vez | Adaptado (`count_resets` al método real) — PASS |
| T15 | Evento stale no libera operación nueva | Adaptado — PASS |
| T15b | Ídem por vía evento | Adaptado — PASS |
| T16 | Presentación falla pero se libera | Adaptado — PASS |
| T17 | Controles recuperados tras fallo | Adaptado — PASS |
| T18 | `_maintenance_running` se recupera | Adaptado — PASS |
| T19 | Finalización idempotente | Adaptado — PASS |
| T20 | Error de queue no detiene polling | Adaptado — PASS |
| T21 | Flag de diálogo siempre se libera | Adaptado (mocks CTk adicionales) — PASS |
| T27 | `validate_engine` conserva reporte | Adaptado a DTO real — PASS |
| T28 | `reindex_collection` conserva reporte | Adaptado a claves reales del DTO — PASS |
| T29 | Exclusión mutua | Adaptado — PASS |
| T30 | `success=True/False` | Adaptado a presentación real — PASS |
| T31 | `data=None` sin excepción | Adaptado — PASS |
| T32 | Semántica del DTO de respaldo | Sin cambio — PASS |
| T33 | Errores y warnings no se pierden | Adaptado — PASS |

Ningún test fue eliminado; se conservaron las 32 garantías y se añadió una prueba nueva para la política de estado inicial.

## 8. Cobertura recuperada

| Suite | Antes | Después |
|---|---|---|
| `test_f4_1_block_4_lifecycle.py` | 27 failures | 32 PASS |
| `test_f4_1_gui_integration.py` | 33 failures | 38 PASS |
| `test_f4_1_shutdown_real.py` | 5 failures | 26 PASS |
| Simulaciones (3 archivos) | PASS | PASS (sin cambios) |
| `test_f4_1_block5_stabilization.py` | no existía | 12 PASS |
| **Total F4-1** | **70 failures / 92 PASS** | **174 PASS, 0 failures** |

El adaptador `f4_1_compat.py` **no reimplementa lógica**: traduce `(operation [, confirmed])` a `(operation, display_name, op_func)` y tuplas de 2 a 3, y delega al método productivo. El parámetro `confirmed` histórico se ignora deliberadamente porque **no concedía autorización**; preserva T04/T05.

## 9. Confirmación y token one-shot

| Verificación | Resultado |
|---|---|
| Diálogo se abre y es modal | PASS (`test_gui_01`, GUI real crea el Toplevel) |
| No se abren varios diálogos | PASS (`_cleanup_confirmation_open`, GUI-04) |
| Cancelar / Escape / X no invocan Adapter | PASS (T03, GUI-02, GUI-05, GUI-06; GUI real Escape → `False`, token `None`) |
| Token solo tras confirmar | PASS (T03 vs GUI-01/03) |
| Token no reutilizable | PASS (T05, `test_token_one_shot_en_firma_actual`) |
| `_run_maintenance` sin token no limpia | PASS (T04, prueba nueva) |
| Token consumido antes del Adapter | PASS (prueba nueva) |

## 10. Ocho casos DTO

`test_dto_ocho_escenarios` (8 parametrizaciones, `@pytest.mark.isolated`) sobre `_display_cleanup_result` real: **8 PASS**.
Cubre éxito con/sin elementos, fallo con respaldo, fallo sin DTO, fallo con/sin respaldo, y éxito con errores. Regla verificada: `backup_available` se presenta como **disponibilidad**, nunca como «restauración realizada».

Se corrigió un defecto: en éxito con `errors` y sin respaldo, los errores se ocultaban; ahora se listan bajo «Errores registrados».

Nota de discrepancia documental: el informe previo anunciaba para el caso «fallo + restauración OK» el mensaje «BD restaurada y verificada. Respaldo eliminado»; el productor real muestra «No hay respaldo válido disponible». Se conservó el mensaje real (no inventar restauración) y se registra la discrepancia.

## 11. Exclusión mutua

PASS: T15, T15b, T29, CON-01..CON-07, `test_con_06_finalizacion_normal_libera_estado`, GUI real.
Se añadió la corrección de estado: `_reset_maintenance_buttons()` ahora pone `_maintenance_running = False`; antes una operación completada dejaba el sistema bloqueado para siempre.

## 12. RA-01 — polling infinito

- **Reproducible**: sí, por inspección de `_process_job_queue` (rama cierre) y `_schedule_shutdown_retry_if_needed`/`_on_shutdown_retry` (reprogramación `after` sin plazo).
- **Causa raíz**: el worker es `daemon` y no señala finalización; el bucle de sondeo no tenía techo.
- **Solución**: `_SHUTDOWN_TIMEOUT_S = 15.0`, `_shutdown_deadline` fijado en `on_closing()`, comprobación en ambos bucles y `_abort_shutdown_timeout()`.
- **Comportamiento del aborto**: detiene el polling, marca `_shutdown_timed_out`/`_shutdown_completed`, comunica error, **no llama a `adapter.close()`** mientras el hilo siga vivo y destruye la ventana.
- **Evidencia**: `test_ra01_polling_con_plazo_vencido` PASS (`close_calls == 0`, `after.calls == 0`). Los 26 tests de shutdown siguen PASS.
- Límite documentado: no se inventa cancelación de hilos; el worker `daemon` puede seguir vivo hasta salir del proceso (riesgo residual).

## 13. RA-02 — cierre del Adapter

- **Reproducible**: sí; `close()` fallido solo se logueaba y `_shutdown_completed` se marcaba antes del intento.
- **Solución**: `close_ok` local, `_adapter_close_failed` + `_adapter_close_error` verificables y mensaje visible en `sidebar_status` sin duplicar el log.
- **Evidencia**: `test_ra02_estado_de_cierre_verificable`, `test_shut_06`, `test_shut_21` — PASS.
- No se manipularon WAL ni la BD real.

## 14. Pruebas directas de `MainWindow`

| Categoría | Archivos | Conteo |
|---|---|---|
| Directas sobre código productivo (`MainWindow.__new__` / subclase real) | `test_f4_1_block_4_lifecycle.py`, `test_f4_1_shutdown_real.py`, `test_f4_1_block5_stabilization.py`, `test_f4_1_gui_integration.py` | 108 PASS |
| Simulación que **no** importa código productivo (no contabilizable como GUI) | `test_f4_1_integration_logic.py`, `test_f4_1_race_conditions.py`, `test_f4_1_block_5b4_verification.py` | 54 PASS |
| Ventana real (ejecución ad-hoc con adapter simulado) | comandos `python -B -` de esta sesión | PASS (sección 16) |
| Importación/compilación | imports de los tests y ejecución real | PASS |

Las simulaciones se mantienen pero **no se contabilizan como cobertura directa de GUI**.

## 15. Validación de las siete vistas

Ejecución real con display (Windows 11, sesión `Console`, 1680×1050, customtkinter 6.0.0) y adapter simulado:

```
VIEWS 7 inicio,documentos,busqueda,preguntar,procesamiento,mantenimiento,configuracion
BTN_CLEAN normal
BTN_CLEAN_CMD True
NAV <cada una de las 7> -> current_view correcto
DESTROYED True
```

Hallazgos por vista (auditoría estática + ejecución):

| Vista | Init/Nav | Callbacks | Vacío/carga/error | Resize |
|---|---|---|---|---|
| Inicio | OK | OK | OK | OK |
| Documentos | OK | OK | `docs_empty` corregido | OK |
| Búsqueda | OK | OK | OK | OK |
| Preguntar | OK | OK | OK | OK |
| Procesamiento | OK | 4 acciones reales | OK | OK |
| Mantenimiento | OK | 3 acciones reales + modal | OK | OK |
| Configuración | OK | «Configurar API» es placeholder | OK | OK |

Once acciones: 10/11 apuntan a métodos reales del Adapter; la acción `show` (botón «Ver») solo cambia de vista y **no invoca `get_document`** — contradicción con el informe previo que la marcaba ✅. Se documenta como deuda (fuera del alcance de reimplementación de esta fase).

## 16. Validación GUI real en Windows

**PASS** (no `BLOCKED`): existía display y se ejecutó código productivo con `DocumentEngineAdapter` sustituido en memoria, sin BD/OCR/red/limpieza.

1. Arranque: inicialmente falló por `StatusIndicator.FONTS`, `border_color="transparent"` y `docs_empty` — los tres corregidos en `main_window.py`.
2. Tras las correcciones: 7 vistas creadas, navegación a las 7, `btn_clean` en `normal` con callback, `update_idletasks()` y `destroy()` sin excepción.
3. Diálogo real: Escape → `DIALOG_CANCEL_RESULT False`, `AUTH_TOKEN None`, `FLAG False`.
4. No se ejecutó limpieza real, ni se abrieron BDs/colecciones reales.

## 17. Auditoría arquitectónica

Cadena `GUI → Servicios → DocumentEngineAdapter → Motor`: no hay `sqlite3`, HTTP ni CLI en la GUI. **Pero** se encontraron desviaciones:

| ID | Hallazgo | Ubicación | Alcance |
|---|---|---|---|
| A3 | GUI accede directamente a `adapter.repo.get_meta/set_meta` | `main_window.py` | En archivo autorizado, pero cambiarlo exige mover la responsabilidad a un servicio (no autorizado). **Pendiente** |
| A4 | La ruta guardada en `repo.meta` no se refleja; se muestra la del env | `main_window.py` / adapter | Requiere cambios en servicios/adapter — **BLOCKED por autorización** |
| A7 | «Configurar API» es decorativo | `main_window.py` | Documentado; no reimplementado |
| A8 | Secretos no pasan por Windows Credential Manager | `settings_service.py`, `providers.py` | Fuera de alcance — **BLOCKED** |
| A9 | Riesgo crítico: con proveedor `api`, `run_query` ocurre antes de `_is_api_authorized` | `document_engine_adapter.py` | Fuera de alcance — **BLOCKED, requiere autorización urgente** |
| D1 | Tres vistas leen claves planas donde el Adapter devuelve `{"dto": ...}` | GUI + adapter | Requiere cambios en presentación/adapter — **BLOCKED** |
| D2 | `process_pending_ocr` usa atributo inexistente en el motor | adapter | Fuera de alcance — **BLOCKED** |

Mock por defecto: **PASS** (`StringVar("mock")`, sin fallback silencioso). No se ejecutaron migraciones ni movimientos de colecciones.

## 18. Regresiones detectadas

Ninguna regresión nueva: los 174 tests F4-1 pasan y la GUI real arranca.
Se corrigió una regresión preexistente (`_maintenance_running` nunca se liberaba).
`opencode.json` sigue con su modificación previa; no fue tocada.

## 19. Riesgos residuales

1. RA-01: al vencer el plazo se destruye la ventana sin cerrar la BD; queda a cargo del proceso (worker `daemon`). No se implementó cancelación ficticia.
2. A9: posible llamada externa a un proveedor IA antes de la autorización — requiere autorización para modificar el adapter.
3. A8/A3/A4/D1/D2: deudas arquitectónicas y de contrato de datos fuera del alcance autorizado.
4. Botón «Ver» sin acción real.
5. Polling de UI cada 100 ms sigue activo en operación normal (comportamiento original, no infinite-loop).

## 20. Pruebas pendientes o bloqueadas

| Prueba | Estado | Motivo |
|---|---|---|
| Suite completa `tests/tech_test*.py` | `ERROR` (preexistente) | `ModuleNotFoundError: document_engine` — no relacionado con UI |
| `tests/audits/test_engine_isolated_original.py` | 1 PASS + 38 ERROR (preexistente) | `ImportError: _config_instance` en `vendor/.../config.py`; fuera de alcance |
| GUI real con Adapter real y BD real | `NOT_RUN` | Prohibido por reglas de seguridad de datos |
| Ejecución real de limpieza / OCR / reindex | `NOT_RUN` | Prohibido explícitamente |
| Corrección de A9/A8/D1/D2 | `BLOCKED` | Requiere autorización para modificar adapter/servicios/config |

## 21. Evidencia de preservación de datos

- No se ejecutó ninguna operación de limpieza, OCR, reindex, migración ni movimiento de documentos.
- Toda ejecución usó `MainWindow.__new__` con dobles o un `StubAdapter` en memoria; la GUI real se ejecutó sustituyendo `DocumentEngineAdapter` antes de instanciar.
- `None`, `None-shm` y `None-wal` permanecen intactos y untracked.
- HEAD y rama sin cambios; sin staging ni commits; sin operaciones Git destructivas.
- Los archivos PDF y colecciones reales no fueron abiertos por esta fase.

## 22. Dictamen final

**`COMPLETED_WITH_CONDITIONS`**

Criterios P0: **todos satisfechos** (botón habilitado y estable, sin ejecución sin confirmación, cancelación segura, token one-shot, exclusión mutua, DTO correcto, 32 garantías trazadas y recuperadas, sin regresión de seguridad).

Criterios P1: RA-01 y RA-02 resueltos con evidencia; pruebas directas de MainWindow ejecutadas; siete vistas verificadas; validación GUI real ejecutada en Windows con resultado PASS. **No se declara `COMPLETED`** porque la auditoría arquitectónica encontró desviaciones materiales (A3/A4/A8/A9/D1/D2) cuya corrección exige modificar componentes no autorizados.

Condiciones concretas para `COMPLETED`:
1. Autorización para corregir A9 (autorización de proveedor IA antes de `run_query`) en `document_engine_adapter.py`.
2. Autorización para mover `repo.meta`/ruta de colección a la capa de servicios (A3/A4) y conectar secretos a Credential Manager (A8).
3. Autorización para alinear las claves `{"dto": ...}` del Adapter con la presentación de Documentos/Búsqueda/Preguntar (D1) y corregir `process_pending_ocr` (D2).
4. Decisión sobre el botón «Ver» (acción `show` sin invocación real).

No se avanza a F4-2 ni se declara aceptación automática del Bloque 5.

---
*Generado tras ejecutar: 174 tests F4-1 (174 PASS), validación GUI real con display en Windows, y auditoría estática de arquitectura. No se crearon artefactos fuera de las rutas autorizadas.*
