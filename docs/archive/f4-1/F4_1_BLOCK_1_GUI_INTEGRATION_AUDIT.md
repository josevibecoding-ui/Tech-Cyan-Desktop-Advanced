# Informe de Auditoría F4-1 Bloque 1 — Auditoría Funcional y Planificación de Integración GUI

**Fecha y hora:** 2026-11-30  
**Sistema operativo:** Windows 11 x64  
**Python:** 3.12.5  
**Rama:** `main`  
**HEAD inicial y final:** `dfc960715f71c6c067c5f523d30d4615d75fca35` (commit consolidado F4-0)  
**Estado Git:** Sin modificaciones en working tree; solo archivos untracked preexistentes conservados.

---

## A. Resumen Ejecutivo

### Estado actual de la integración
La operación `clean_derived_data()` está **completamente implementada y validada** en el motor (F4-0 cerrado con commit `dfc9607`). Sin embargo, la **integración en la GUI está pendiente**: el botón `btn_clean` existe en la interfaz pero permanece **deshabilitado permanentemente** (`state="disabled"`) desde la auditoría F4-0 (26/11/2026, Must Fix #2).

### Principales hallazgos
| Hallazgo | Severidad | Resumen |
|---|---|---|
| `btn_clean` deshabilitado | HIGH | Botón existe y está conectado al flujo de mantenimiento, pero `state="disabled"` impide cualquier interacción. |
| Sin confirmación explícita | HIGH | No existe diálogo de confirmación antes de ejecutar operación destructiva. |
| Presentación de resultados incompleta | MEDIUM | `_display_maintenance_result()` para `clean_derived_data` solo muestra `detail` (campo que no existe en el DTO real). |
| Arquitectura adecuada | INFORMATIONAL | Flujo GUI → thread → Adapter → OperationResult → UI callback ya implementado para otras operaciones. |
| Pruebas GUI inexistentes | MEDIUM | No hay tests automatizados para la vista de mantenimiento ni para `btn_clean`. |
| Contrato DTO coherente | INFORMATIONAL | `CleanupReportDTO` normalizado (Bloque 6B): `items_removed`, `backup_available`, `restoration_possible`, `errors`. |

### Riesgos
1. **Activación prematura:** Habilitar `btn_clean` sin confirmación explícita viola la política `safe` (respaldos obligatorios, confirmación inequívoca).
2. **Interpretación errónea de resultados:** El código actual espera `res_data.get('detail')` que no existe en `CleanupReportDTO` — mostraría `"N/A"` o vacío.
3. **Falta de pruebas de regresión GUI:** Cambios en la vista de mantenimiento podrían romper operaciones existentes (`validate_engine`, `reindex_collection`).

### Nivel de preparación para F4-1
**READY_WITH_CONDITIONS** — La arquitectura soporta la integración, pero se requieren: (1) diseño de confirmación explícita, (2) corrección de presentación de resultados, (3) pruebas de integración antes de habilitar el botón.

---

## B. Auditoría de GUI

### B.1 Estado de `btn_clean`

**Archivo:** `src/tech_cyan/ui/main_window.py` líneas 166–172

```python
self.btn_clean = ctk.CTkButton(
    self.maintenance_frame, text="Limpiar Datos Derivados", width=180,
    command=lambda: self._run_maintenance("clean_derived_data"),
    fg_color="#C0392B", hover_color="#A93226",
    state="disabled"  # No implementado (auditoría 26/11/2026, Must Fix #2)
)
```

| Atributo | Valor | Observación |
|---|---|---|
| Texto | "Limpiar Datos Derivados" | Claro y descriptivo |
| Color | Rojo (`#C0392B`) / Hover `#A93226` | Diferenciado visualmente (advertencia) |
| Callback | `lambda: self._run_maintenance("clean_derived_data")` | Conectado al flujo estándar |
| Estado | `"disabled"` | **Bloquea toda interacción** |
| Comentario | "No implementado (auditoría 26/11/2026, Must Fix #2)" | Documentación de decisión intencional |

**Conclusión:** El botón está **diseñado, posicionado y conectado** al flujo de mantenimiento, pero **intencionalmente deshabilitado** a la espera de autorización para F4-1.

---

### B.2 Flujo de mantenimiento (`_run_maintenance`)

**Archivo:** `src/tech_cyan/ui/main_window.py` líneas 263–298

```python
def _run_maintenance(self, operation: str):
    if not self.adapter:
        return
    op_map = {
        "validate_engine": self.adapter.validate_engine,
        "reindex_collection": self.adapter.reindex_collection,
        "clean_derived_data": self.adapter.clean_derived_data,
    }
    op_func = op_map.get(operation)
    if not op_func:
        return
    def do_maintenance():
        try:
            result = op_func()
            self._job_queue.put(("maintenance_result", (operation, result)))
        except Exception as e:
            self._job_queue.put(("error", str(e)))
    # Deshabilitar botones durante la operación
    self.btn_validate.configure(state="disabled")
    self.btn_reindex.configure(state="disabled")
    # btn_clean ya está deshabilitado permanentemente (no implementado)
    threading.Thread(target=do_maintenance, daemon=True).start()
    self.status_label.configure(text=f"Ejecutando {operation}...")
    self.progress_bar.set(0.1)
    # Limpiar resultado anterior
    self.maintenance_result.configure(state="normal")
    self.maintenance_result.delete("1.0", "end")
    self.maintenance_result.insert("1.0", f"Ejecutando {operation}...")
    self.maintenance_result.configure(state="disabled")
```

**Análisis:**

| Aspecto | Estado | Observación |
|---|---|---|
| Mapeo de operaciones | ✅ Completo | `"clean_derived_data"` mapeado a `self.adapter.clean_derived_data` |
| Ejecución en segundo plano | ✅ Implementado | `threading.Thread(daemon=True)` + `queue.Queue` thread-safe |
| Deshabilitación de botones | ✅ Parcial | `btn_validate` y `btn_reindex` deshabilitados; `btn_clean` ya está disabled |
| Indicador de progreso | ✅ Parcial | `progress_bar.set(0.1)` inicial; sin actualizaciones intermedias |
| Cola de resultados | ✅ Implementado | `_job_queue.put(("maintenance_result", (operation, result)))` |
| Manejo de excepciones | ✅ Básico | Captura `Exception` y envía como `"error"` |

**Brecha identificada:** No hay **confirmación explícita del usuario** antes de lanzar la operación. El flujo actual ejecuta inmediatamente al hacer clic.

---

### B.3 Presentación de resultados (`_display_maintenance_result`)

**Archivo:** `src/tech_cyan/ui/main_window.py` líneas 421–466

```python
elif operation == "clean_derived_data":
    output.append("Limpieza de datos derivados:")
    output.append(f"  Detalle: {res_data.get('detail', result.message)}")
```

**Problema crítico:** `CleanupReportDTO` (normalizado en F4-0 Bloque 6B) tiene los campos:
- `items_removed: int`
- `backup_available: bool`
- `restoration_possible: bool`
- `errors: List[str]`

**NO tiene campo `detail`.** El código actual mostraría `"N/A"` o el mensaje genérico `result.message`, **perdiendo toda la información semántica del DTO** (ítems eliminados, estado del backup, posibilidad de restauración, errores específicos).

**Comparación con operaciones existentes:**

| Operación | Campos presentados | Completitud |
|---|---|---|
| `validate_engine` | integrity_sqlite, foreign_key_issues, fts_coherence, docs sin hash, OCR pendientes, calidad | ✅ Completa |
| `reindex_collection` | fts_rebuild, ocr_processed, validation | ✅ Completa |
| `clean_derived_data` | solo `detail` (inexistente) | ❌ **Incompleta** |

---

### B.4 Confirmación explícita

**Estado actual:** **No existe** ningún mecanismo de confirmación antes de ejecutar operaciones de mantenimiento.

**Requisito (según AGENTS.md y política `safe`):** Antes de `clean_derived_data()`, la GUI debe mostrar un diálogo que explique inequívocamente:
- Se eliminarán datos derivados (textos extraídos, metadatos OCR, índice FTS5, artefactos derivados).
- Los PDF originales **no** serán modificados.
- Se generará un respaldo verificable **antes** de la limpieza.
- La restauración depende de que el respaldo siga siendo válido al finalizar.
- La operación puede tardar según el tamaño de la base de datos.
- El usuario debe confirmar explícitamente (botón "Confirmar" / "Cancelar").

---

## C. Auditoría del Motor

### C.1 Contrato de `clean_derived_data()`

**Archivo:** `vendor/document_engine/src/documental/document_engine_adapter.py` línea 2622

```python
def clean_derived_data(self) -> OperationResult:
```

| Aspecto | Detalle |
|---|---|
| Parámetros | Ninguno (usa estado interno del adapter) |
| Retorno | `OperationResult` con `data: Dict` = `CleanupReportDTO.to_dict()` |
| Precondición | `_verify_backup_before_destructive()` debe pasar |
| Backup | SQLite Backup API → archivo `*.bak_cleanup_<timestamp>` |
| Verificación | `PRAGMA integrity_check` en modo RO + snapshot lógico |
| Transacción | `Repository.unit_of_work()` (commit/rollback automático) |
| Recuperación | `recover()`: cierra repo, `src.backup(dst)`, verifica integridad/FK/snapshot, reabre repo |
| Eliminación backup | Solo tras éxito confirmado + verificación post-commit; `remove_backup_files()` maneja `-wal`/`-shm` |
| Excepciones | Capturadas internamente; convierten a `OperationResult(success=False, ...)` |

**Estados de retorno posibles:**

| Escenario | `success` | `data` (CleanupReportDTO) | `message` | `error` |
|---|---|---|---|---|
| Éxito completo | `True` | `items_removed=N, backup_available=False, restoration_possible=False, errors=[]` | "Limpieza completada: N elementos" | `None` |
| Fallo creación backup | `False` | `items_removed=0, backup_available=False, restoration_possible=False, errors=[...]` | "Limpieza abortada: no se pudo crear backup..." | `"BackupError"` |
| Fallo verificación backup | `False` | `items_removed=0, backup_available=False, restoration_possible=False, errors=[...]` | "Limpieza abortada: backup no verificado..." | `str(e)` |
| Fallo limpieza + restauración OK | `False` | `items_removed=0, backup_available=False, restoration_possible=False, errors=[...]` | "Limpieza falló, BD restaurada y verificada..." | `str(original_error)` |
| Fallo limpieza + restauración fallida | `False` | `items_removed=0, backup_available=True, restoration_possible=True, errors=[...]` | "Limpieza falló y restauración no disponible..." | `str(original_error)` |
| Fallo limpieza + restauración no verificada | `False` | `items_removed=0, backup_available=True, restoration_possible=True, errors=[...]` | "Limpieza falló; restauración no verificada..." | `str(original_error)` |
| Éxito con error eliminando backup | `False` | `items_removed=N, backup_available=True, restoration_possible=True, errors=[...]` | "Limpieza completada con errores de temporales..." | `str(cleanup_errors)` |

---

### C.2 `CleanupReportDTO`

**Archivo:** `vendor/document_engine/src/documental/models.py` líneas 202–215

```python
@dataclass
class CleanupReportDTO:
    items_removed: int = 0
    backup_available: bool = False
    restoration_possible: bool = False
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CleanupReportDTO':
        return cls(**data)
```

**Semántica (F4-0 Bloque 6/6B):**
- `backup_available` = `restoration_possible` = `has_valid_backup()` (backup verificado, no eliminado, archivo existe, tamaño > 0).
- `items_removed` = eliminaciones persistentes confirmadas (0 si hay rollback/restauración).
- `errors` = lista acumulada sin duplicar error original.

---

### C.3 `OperationResult`

**Archivo:** `vendor/document_engine/src/documental/models.py` líneas 10–32

```python
@dataclass
class OperationResult:
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = field(default=None)
    warnings: List[str] = field(default_factory=list)
    error: Optional[str] = field(default=None)

    @classmethod
    def success_result(cls, message: str, data: Optional[Dict[str, Any]] = None) -> OperationResult:
    @classmethod
    def error_result(cls, message: str, error: Optional[str] = None) -> OperationResult:
```

**Interpretación para GUI:**
| Campo | Uso en GUI |
|---|---|
| `success` | Determina si mostrar "Éxito" vs "Error" |
| `message` | Mensaje principal legible por humano |
| `data` | Dict con DTO serializado (cuando `success=True` o error con datos) |
| `error` | Código/identificador de error técnico (para logging/debug) |
| `warnings` | Avisos no bloqueantes (actualmente no usado por `clean_derived_data`) |

**Casos edge:**
- `data = None`: posible en errores tempranos (ej. `BackupError` antes de crear DTO). La GUI no debe asumir campos.
- `success=False` pero `data` presente: error con información de estado (backup disponible, restauración posible).

---

## D. Arquitectura

### D.1 Flujo actual de llamadas

```
Usuario clic btn_clean
    → _run_maintenance("clean_derived_data")
        → threading.Thread(target=do_maintenance)
            → adapter.clean_derived_data()  [bloqueante, síncrono]
            → _job_queue.put(("maintenance_result", (op, result)))
    → _process_job_queue() [poll cada 100ms en hilo principal]
        → _display_maintenance_result((operation, result))
            → Actualiza widgets (textbox, progress_bar, status_label, botones)
```

### D.2 Responsabilidades por capa

| Capa | Responsabilidad | Estado |
|---|---|---|
| **GUI (MainWindow)** | Presentación, confirmación usuario, orquestación thread-safe, actualización widgets | Parcial (falta confirmación, presentación DTO) |
| **Adapter (DocumentEngineAdapter)** | Lógica de negocio, backup, transacción, recuperación, DTO | ✅ Completa (F4-0) |
| **Repository** | Acceso SQLite, `unit_of_work()`, esquema | ✅ Completa |
| **Models** | DTOs, OperationResult, serialización | ✅ Completa |

### D.3 Desviaciones arquitectónicas detectadas

| Desviación | Severidad | Archivo | Evidencia |
|---|---|---|---|
| GUI accede a `_get_tcda_collection_root()` (método privado) | LOW | `main_window.py:212` | `_get_tcda_collection_root()` no es parte del contrato público del Adapter. |
| GUI usa `OperationResult` directamente | INFORMATIONAL | `main_window.py:16, 326, 369, 378, 421` | Correcto — es el contrato público. |
| No hay servicio intermedio (service layer) | INFORMATIONAL | — | GUI llama directo al Adapter; aceptable para arquitectura actual. |
| `_run_maintenance` no distingue operaciones destructivas vs solo lectura | MEDIUM | `main_window.py:263` | `validate_engine` y `reindex_collection` no requieren confirmación; `clean_derived_data` sí. |

---

## E. Matriz de Cobertura de Pruebas

| Caso de prueba | Clasificación | Evidencia / Ubicación |
|---|---|---|
| **A1** Botón deshabilitado | **COVERED** | `test_f4_0_pending.py` A1 PASS; código: `state="disabled"` línea 170 |
| **A2** Confirmación explícita | **NOT_COVERED** | No existe diálogo; `test_f4_0_pending.py` A2 NOT_RUN |
| **A3** Prevención doble ejecución | **PARTIAL** | Botón disabled permanente previene; pero al habilitarse, `_run_maintenance` deshabilita botones durante ejecución — mecanismo existe pero no probado |
| **A4** Ejecución en segundo plano | **COVERED** | `test_f4_0_pending.py` A4 PASS; `threading.Thread` + `queue.Queue` verificado |
| **A5** Presentación `CleanupReportDTO` | **NOT_COVERED** | Código espera `detail` inexistente; DTO real tiene 4 campos |
| **B1** Activación botón | **NOT_COVERED** | Requiere cambio `state="disabled"` → `"normal"` + confirmación |
| **B2** Cancelación usuario | **NOT_COVERED** | No hay diálogo de confirmación con botón Cancelar |
| **B3** Ejecución limpieza exitosa | **NOT_COVERED** | Pruebas Adapter existen (`test_f4_0_cleanup.py` C03 PASS), pero no integración GUI |
| **B4** Ejecución limpieza fallida | **NOT_COVERED** | Pruebas Adapter existen (B04, V01, etc. PASS), pero no integración GUI |
| **B5** Respaldo disponible | **NOT_COVERED** | DTO tiene `backup_available`/`restoration_possible`; GUI no los muestra |
| **B6** Respaldo no disponible | **NOT_COVERED** | Igual que B5 |
| **B7** Restauración posible | **NOT_COVERED** | Igual que B5 |
| **B8** Restauración no posible | **NOT_COVERED** | Igual que B5 |
| **B9** Datos resultado ausentes | **NOT_COVERED** | `data` puede ser `None`; GUI no maneja este caso |
| **B10** Excepción inesperada | **PARTIAL** | `_run_maintenance` captura `Exception` → envía `"error"`; `_show_error` muestra en status bar |
| **B11** Doble ejecución | **NOT_COVERED** | Botón disabled permanente previene; mecanismo de deshabilitación existe pero no probado |
| **B12** Bloqueo/recuperación controles | **PARTIAL** | Botones deshabilitados durante ejecución; re-habilitados en `_display_maintenance_result`; no probado con `clean_derived_data` |

**Leyenda:** COVERED = probado automatizado; PARTIAL = mecanismo existe pero no validado end-to-end; NOT_COVERED = no implementado o no probado.

---

## F. Hallazgos

| ID | Descripción | Severidad | Archivo / Ubicación | Evidencia | Impacto | Recomendación | Bloque propuesto |
|---|---|---|---|---|---|---|---|
| **F4-1-01** | `btn_clean` permanentemente deshabilitado | HIGH | `main_window.py:170` | `state="disabled"` con comentario "No implementado" | Usuario no puede acceder a funcionalidad implementada | Habilitar tras confirmación explícita y corrección presentación | Bloque 3 |
| **F4-1-02** | Falta confirmación explícita antes de operación destructiva | HIGH | `main_window.py:263` | `_run_maintenance` ejecuta inmediatamente sin diálogo | Violación política `safe`; riesgo de pérdida accidental de datos | Añadir `CTkMessagebox` o diálogo personalizado con explicación completa | Bloque 2 |
| **F4-1-03** | Presentación de resultados usa campo inexistente `detail` | MEDIUM | `main_window.py:455` | `res_data.get('detail', result.message)` — `detail` no existe en `CleanupReportDTO` | Usuario no ve ítems eliminados, estado backup, posibilidad restauración, errores | Reescribir rama `clean_derived_data` en `_display_maintenance_result` para usar campos reales del DTO | Bloque 3 |
| **F4-1-04** | No hay pruebas de integración GUI | MEDIUM | `scripts/tests/` | No existen tests que ejerciten `MainWindow._run_maintenance` con `clean_derived_data` | Riesgo de regresión en operaciones mantenimiento existentes | Crear tests de integración GUI (headless o con `pytest-qt`/`customtkinter` testing) | Bloque 5 |
| **F4-1-05** | `_run_maintenance` no distingue operaciones que requieren confirmación | MEDIUM | `main_window.py:263` | Mismo flujo para `validate_engine`, `reindex_collection`, `clean_derived_data` | `clean_derived_data` necesita confirmación; otras no | Añadir parámetro `requires_confirmation` o registro de operaciones destructivas | Bloque 2 |
| **F4-1-06** | Acceso a método privado `_get_tcda_collection_root()` | LOW | `main_window.py:212` | `self.adapter._get_tcda_collection_root()` | Acoplamiento a implementación interna; podría romperse en refactor | Exponer método público `get_collection_status()` o similar en Adapter | Bloque 2 (opcional) |
| **F4-1-07** | Indicador de progreso no actualizado durante operación larga | LOW | `main_window.py:291` | `progress_bar.set(0.1)` fijo; sin callbacks de progreso | Usuario no percibe avance en BD grandes | Evaluar añadir `job_progress` queue messages desde Adapter (requiere cambios en Adapter) | Bloque 4 (opcional) |
| **F4-1-08** | Manejo de `data=None` en resultados de error | LOW | `main_window.py:432` | `res_data = result.data or {}` — asume dict | Si `data=None`, muestra diccionario vacío; no informa estado backup | Verificar `if result.data:` antes de acceder; mostrar mensaje genérico si ausente | Bloque 3 |

---

## G. Plan de Implementación

### Bloque 2 — Diseño técnico y contrato de integración
| Ítem | Detalle |
|---|---|
| **Objetivo** | Definir flujo completo: confirmación → ejecución → presentación resultados |
| **Archivos afectados** | `main_window.py` (nuevos métodos), `models.py` (verificar contrato), documentación |
| **Cambios previstos** | 1. Añadir `_confirm_cleanup()` con diálogo modal explicativo<br>2. Modificar `_run_maintenance` para aceptar `requires_confirmation=True`<br>3. Diseñar `_display_cleanup_result()` dedicado usando campos reales del DTO<br>4. Documentar matriz de estados éxito/error/backup |
| **Pruebas requeridas** | - Unitarias: `_confirm_cleanup` retorna `True/False`<br>- Estáticas: verificación de campos DTO en código de presentación |
| **Riesgos** | Diálogo modal bloquea hilo principal — debe ser thread-safe |
| **Criterios aceptación** | - Diálogo muestra 5 puntos requeridos (sección B.4)<br>- Cancelación aborta sin llamar Adapter<br>- Confirmación llama `_run_maintenance` normalmente |
| **Dependencias** | Ninguna (solo GUI) |

### Bloque 3 — Integración funcional mínima
| Ítem | Detalle |
|---|---|
| **Objetivo** | Habilitar `btn_clean` y conectar flujo completo funcional |
| **Archivos afectados** | `main_window.py` |
| **Cambios previstos** | 1. Cambiar `btn_clean state="disabled"` → `"normal"`<br>2. Integrar `_confirm_cleanup()` en callback<br>3. Implementar `_display_cleanup_result()` con campos: `items_removed`, `backup_available`, `restoration_possible`, `errors`<br>4. Manejar `data=None` y `success=False` con backup disponible |
| **Pruebas requeridas** | - Integración: clic → confirmación → ejecución → presentación (mock Adapter)<br>- Regresión: `validate_engine` y `reindex_collection` siguen funcionando |
| **Riesgos** | Activación prematura sin pruebas completas |
| **Criterios aceptación** | - Botón habilitado y funcional<br>- Confirmación mostrada y respetada<br>- Resultados muestran campos DTO reales<br>- Sin regresión en otras operaciones mantenimiento |
| **Dependencias** | Bloque 2 completado |

### Bloque 4 — Manejo de estados y errores
| Ítem | Detalle |
|---|---|
| **Objetivo** | Robustez: ejecución en curso, prevención doble ejecución, cancelación, errores inesperados |
| **Archivos afectados** | `main_window.py` |
| **Cambios previstos** | 1. Flag `self._maintenance_running` para prevenir doble clic<br>2. Deshabilitar `btn_clean` durante ejecución (además de confirmación)<br>3. Restauración garantizada de estado botones en `finally`<br>4. Mejora `_show_error` para errores de mantenimiento<br>5. (Opcional) Progreso real si Adapter emite eventos |
| **Pruebas requeridas** | - Doble clic rápido no lanza dos operaciones<br>- Excepción en Adapter no deja botones deshabilitados<br>- Error de conexión muestra mensaje claro |
| **Riesgos** | Complejidad de estado en GUI thread-safe |
| **Criterios aceptación** | - No doble ejecución posible<br>- Controles siempre recuperan estado habilitado<br>- Errores informativos |
| **Dependencias** | Bloque 3 |

### Bloque 5 — Pruebas de integración y regresión
| Ítem | Detalle |
|---|---|
| **Objetivo** | Cobertura automatizada de flujos GUI + Adapter |
| **Archivos afectados** | Nuevo: `scripts/tests/test_f4_1_gui_integration.py` (o similar) |
| **Cambios previstos** | 1. Tests headless de `MainWindow` (sin bucle principal completo)<br>2. Mock de `DocumentEngineAdapter` para escenarios éxito/error/backup<br>3. Verificación de presentación de resultados (widgets actualizados)<br>4. Regresión: `validate_engine`, `reindex_collection` intactos<br>5. Aislamiento: BD temporales, sin datos reales |
| **Pruebas requeridas** | - 10+ casos: éxito, error creación backup, error verificación, fallo limpieza+restauración, fallo limpieza+sin restauración, confirmación cancelada, doble clic, excepción Adapter, data=None, regresión operaciones existentes |
| **Riesgos** | Testing GUI requiere entorno gráfico (Xvfb/headless) o mocks extensivos |
| **Criterios aceptación** | - Suite pasa en CI/local sin GUI real<br>- Cobertura >80% rutas `_run_maintenance` + `_display_maintenance_result`<br>- Regresión 0 fallos |
| **Dependencias** | Bloques 2–4 |

### Bloque 6 — Auditoría final de integración
| Ítem | Detalle |
|---|---|
| **Objetivo** | Verificar cierre técnico F4-1 |
| **Actividad** | Inspección de cambios, evidencia pruebas, revisión arquitectura, verificación seguridad, dictamen |
| **Entregable** | `docs/audits/F4_1_FINAL_INTEGRATION_AUDIT.md` |

---

## H. Restricciones y Pendientes

| Ítem | Estado | Impacto en F4-1 |
|---|---|---|
| **AUD-05** (residuos `reindex_collection`) | Pendiente, deuda separada | **Ninguno directo** — no modifica `clean_derived_data` ni su integración |
| **V05** (mecanismo alternativo restauración) | NOT_RUN en F4-0 | **Ninguno** — restauración principal verificada (V03/V04) |
| **C17–C20** (inyectores fallo limpieza) | NOT_RUN en F4-0 | **Ninguno** — cubiertos por R01/R02, D1P/D1F, V06 en arnés recuperación |
| **Validación GUI real** | No realizada en este bloque | Requerida en Bloque 5 (tests headless) |
| **Bug CLI `cmd_rebuild_index` (conn undefined)** | **Ya corregido** en commit F4-0 | Verificado: `with repo.unit_of_work() as conn:` línea 244 en `cli.py` actual |

---

## I. Dictamen

### ✅ READY_WITH_CONDITIONS

**Justificación:**
1. **Arquitectura lista:** El flujo GUI → thread → Adapter → OperationResult → UI callback ya está implementado y probado para `validate_engine` y `reindex_collection`. Solo falta conectar `clean_derived_data`.
2. **Motor completo:** `clean_derived_data()` implementado, verificado y con contrato DTO normalizado (F4-0 cerrado).
3. **Bloqueadores identificados y acotados:** (a) Botón deshabilitado intencionalmente, (b) Falta confirmación explícita, (c) Presentación de resultados incompleta. Todos son cambios **solo en GUI** (`main_window.py`).
4. **Riesgos controlados:** No se requieren cambios en Adapter, Models, Repository, CLI ni esquemas. AUD-05 y pruebas pendientes F4-0 no bloquean la integración GUI.
5. **Plan incremental definido:** 5 bloques técnicos con criterios de aceptación claros, dependencias explícitas y sin ampliación de alcance.

**Condiciones para proceder:**
- Autorización expresa para Bloque 2 (diseño confirmación + presentación DTO).
- No habilitar `btn_clean` hasta Bloque 3 con pruebas de integración.
- Respetar política `safe`: confirmación inequívoca, respaldo verificable, sin ejecución automática.

---

## J. Confirmaciones de Cierre de Auditoría

- ✅ Commit inicial verificado (`dfc960715f71c6c067c5f523d30d4615d75fca35`).
- ✅ Flujo real de `btn_clean` inspeccionado (deshabilitado, conectado a `_run_maintenance`).
- ✅ `_run_maintenance()` inspeccionado (mapeo, threading, queue, deshabilitación botones).
- ✅ `_display_maintenance_result()` inspeccionado (campo `detail` inexistente detectado).
- ✅ Contrato real del Adapter verificado (`clean_derived_data` firma, retorno, estados).
- ✅ `CleanupReportDTO` verificado (4 campos, defaults `False/False`, serialización).
- ✅ `OperationResult` verificado (success, message, data, warnings, error, factories).
- ✅ Separación arquitectónica analizada (GUI → Adapter directo, sin servicio intermedio).
- ✅ Cobertura de pruebas revisada (matriz completa, 14 casos clasificados).
- ✅ Plan incremental elaborado (6 bloques, dependencias, criterios).
- ✅ Riesgos y pendientes documentados (AUD-05, V05, C17–C20, validación GUI).
- ✅ Informe creado en `docs/audits/F4_1_BLOCK_1_GUI_INTEGRATION_AUDIT.md`.
- ✅ **Ningún archivo modificado** durante esta auditoría.
- ✅ Estado Git final: `HEAD = dfc9607...`, working tree solo untracked preexistentes.

---

*Fin del informe — F4-1 Bloque 1 — 2026-11-30*