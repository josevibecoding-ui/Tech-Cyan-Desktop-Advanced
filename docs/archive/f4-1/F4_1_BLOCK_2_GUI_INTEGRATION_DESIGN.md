# Diseño Técnico F4-1 Bloque 2 — Integración de Limpieza en la GUI

**Fecha:** 2026-11-30  
**Sistema operativo:** Windows 11 x64  
**Python:** 3.12.5  
**Rama:** `main`  
**HEAD:** `dfc960715f71c6c067c5f523d30d4615d75fca35` (commit consolidado F4-0)  
**Estado Git inicial:** Solo archivos untracked preexistentes; sin cambios staged ni modified.

---

## 1. Arquitectura actual (inspección real)

### 1.1 Flujo GUI → Adapter

```
MainWindow (hilo principal)
    ├── _run_maintenance("clean_derived_data")
    │       └── threading.Thread(daemon=True)
    │             └── adapter.clean_derived_data()  [bloqueante, síncrono]
    │                   └── OperationResult(data=CleanupReportDTO.to_dict())
    └── _job_queue.put(("maintenance_result", (op, result)))
          ↓  _process_job_queue() (poll 100ms, hilo principal)
    _display_maintenance_result((operation, result))
          └── Actualiza: maintenance_result (CTkTextbox), status_label, progress_bar, botones
```

### 1.2 Firmas y contratos reales

**Adapter** (`vendor/document_engine/src/documental/document_engine_adapter.py:2622`):
```python
def clean_derived_data(self) -> OperationResult:
```

**OperationResult** (`vendor/document_engine/src/documental/models.py:10-32`):
```python
@dataclass
class OperationResult:
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = field(default=None)
    warnings: List[str] = field(default_factory=list)
    error: Optional[str] = field(default=None)
    
    @classmethod
    def success_result(cls, message: str, data: Optional[Dict[str, Any]] = None)
    @classmethod
    def error_result(cls, message: str, error: Optional[str] = None)
```

**CleanupReportDTO** (`vendor/document_engine/src/documental/models.py:202-215`):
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

### 1.3 Estados de retorno de `clean_derived_data()` (F4-0 Bloques 5-6B)

| Escenario | `success` | `data` (DTO) | `message` | `error` |
|---|---|---|---|---|
| Éxito completo | `True` | `items_removed=N, backup_available=False, restoration_possible=False, errors=[]` | "Limpieza completada: N elementos" | `None` |
| Fallo creación backup | `False` | `items_removed=0, backup_available=False, restoration_possible=False, errors=[...]` | "Limpieza abortada: no se pudo crear backup..." | `"BackupError"` |
| Fallo verificación backup | `False` | `items_removed=0, backup_available=False, restoration_possible=False, errors=[...]` | "Limpieza abortada: backup no verificado..." | `str(e)` |
| Fallo limpieza + restauración OK | `False` | `items_removed=0, backup_available=False, restoration_possible=False, errors=[...]` | "Limpieza falló, BD restaurada y verificada..." | `str(original_error)` |
| Fallo limpieza + restauración fallida | `False` | `items_removed=0, backup_available=True, restoration_possible=True, errors=[...]` | "Limpieza falló y restauración no disponible..." | `str(original_error)` |
| Fallo limpieza + restauración no verificada | `False` | `items_removed=0, backup_available=True, restoration_possible=True, errors=[...]` | "Limpieza falló; restauración no verificada..." | `str(original_error)` |
| Éxito con error eliminando backup | `False` | `items_removed=N, backup_available=True, restoration_possible=True, errors=[...]` | "Limpieza completada con errores de temporales..." | `str(cleanup_errors)` |

**Regla clave:** `backup_available == restoration_possible` siempre (derivados de `has_valid_backup()`).

---

## 2. Flujo de confirmación (Diseño)

### 2.1 Diálogo modal propuesto

```mermaid
flowchart TD
    A[Usuario clic btn_clean] --> B{Mostrar diálogo modal}
    B --> C[Título: "Confirmar limpieza de datos derivados"]
    C --> D[Mensaje explicativo - 5 puntos]
    D --> E[Botón "Cancelar" / Botón "Confirmar"]
    E -->|Cancelar| F[Cerrar diálogo - No invocar Adapter]
    E -->|Confirmar| G[_run_maintenance con flag confirmed=True]
```

### 2.2 Texto del diálogo

**Título:** `Confirmar limpieza de datos derivados`

**Cuerpo:**
```
Esta operación eliminará permanentemente los siguientes datos derivados de la base de datos:
• Textos extraídos de las páginas (OCR y extracción digital)
• Metadatos de extracción/OCR (método, calidad, motor, idioma, versión)
• Índice de búsqueda FTS5
• Artefactos marcados como 'derived'

Lo que NO se modifica:
✓ Documentos originales y archivos PDF (solo lectura)
✓ Estructura de páginas, relaciones y claves
✓ Historial de procesamiento, configuración y perfiles

Mecanismo de seguridad:
• Se crea un respaldo verificado ANTES de cualquier modificación
• Si ocurre un error, la base de datos se restaura automáticamente desde el respaldo
• El respaldo solo se elimina tras confirmar que la limpieza fue exitosa
• La operación puede tardar varios minutos según el tamaño de la base de datos

¿Desea continuar?
```

**Botones:**
- `Cancelar` — Cierra el diálogo, no ejecuta nada, `btn_clean` permanece habilitado.
- `Confirmar` — Cierra el diálogo, invoca `_run_maintenance("clean_derived_data", confirmed=True)`.

### 2.3 Implementación técnica

Nuevo método en `MainWindow`:
```python
def _confirm_cleanup(self) -> bool:
    """Muestra diálogo de confirmación. Retorna True si usuario confirma."""
    # Usar CTkMessagebox o CTkToplevel personalizado
    # Debe ser modal y thread-safe (ejecutarse en hilo principal)
```

Modificación en callback de `btn_clean`:
```python
command=lambda: self._on_cleanup_requested()
```

Nuevo handler:
```python
def _on_cleanup_requested(self):
    if self._confirm_cleanup():
        self._run_maintenance("clean_derived_data")
```

---

## 3. Máquina de estados de los controles

### 3.1 Estados de `btn_clean`

```mermaid
stateDiagram-v2
    [*] --> HABILITADO: App lista
    HABILITADO --> CONFIRMACION: clic usuario
    CONFIRMACION --> HABILITADO: Cancelar
    CONFIRMACION --> EN_EJECUCION: Confirmar
    EN_EJECUCION --> HABILITADO: Éxito / Error / Excepción
    EN_EJECUCION --> EN_EJECUCION: (prevención doble clic)
```

| Estado | `btn_clean` | `btn_validate` | `btn_reindex` | Comportamiento |
|---|---|---|---|---|
| **Inicial / Listo** | `normal` | `normal` | `normal` | Usuario puede iniciar cualquier operación |
| **Confirmación** | `normal` | `normal` | `normal` | Diálogo modal abierto; clic en `btn_clean` no hace nada (prevención doble clic) |
| **En ejecución** | `disabled` | `disabled` | `disabled` | Thread activo; `_maintenance_running = True` |
| **Finalización (éxito/error)** | `normal` | `normal` | `normal` | Controles restaurados en `finally` |
| **Excepción inesperada** | `normal` | `normal` | `normal` | Garantizado por `try/finally` en `_display_maintenance_result` |

### 3.2 Flag de prevención de doble ejecución

Nuevo atributo en `MainWindow.__init__`:
```python
self._maintenance_running: bool = False
```

En `_run_maintenance`:
```python
def _run_maintenance(self, operation: str, confirmed: bool = False):
    if not self.adapter or self._maintenance_running:
        return
    
    # Para clean_derived_data, exigir confirmación previa
    if operation == "clean_derived_data" and not confirmed:
        if not self._confirm_cleanup():
            return
    
    self._maintenance_running = True
    try:
        # ... resto del método existente ...
    finally:
        # La restauración real de botones ocurre en _display_maintenance_result
        # pero el flag se limpia aquí para permitir nueva operación
        pass
```

En `_display_maintenance_result`:
```python
finally:
    self._maintenance_running = False
    self.btn_validate.configure(state="normal")
    self.btn_reindex.configure(state="normal")
    self.btn_clean.configure(state="normal")
```

---

## 4. Contrato de presentación del DTO

### 4.1 Reglas de interpretación (F4-0 Bloque 6/6B)

| Campo DTO | Significado | Qué NO significa |
|---|---|---|
| `backup_available` | Existe respaldo válido, verificado, no eliminado, archivo presente, tamaño > 0 | No significa que se haya restaurado |
| `restoration_posible` | **Idéntico a `backup_available`** (mismo cálculo) | No significa restauración intentada/ejecutada/verificada |
| `items_removed` | Eliminaciones persistentes confirmadas (0 si hubo rollback/restauración) | No incluye eliminaciones transitorias revertidas |
| `errors` | Lista acumulada sin duplicar error original | No todos son fatales; `success=False` es la señal principal |

**La GUI NO debe presentar como sinónimos:**
- Respaldo disponible ≠ Restauración intentada ≠ Restauración ejecutada ≠ Restauración verificada ≠ Restauración fallida

### 4.2 Matriz de presentación

| Caso | `success` | `data` (DTO) | Qué mostrar |
|---|---|---|---|
| **Limpieza exitosa, respaldo eliminado** | `True` | `items_removed=N, backup_available=False, restoration_possible=False, errors=[]` | ✅ "Limpieza completada: N elementos eliminados. Respaldo eliminado tras verificación." |
| **Limpieza exitosa, respaldo conservado (error unlink)** | `False` | `items_removed=N, backup_available=True, restoration_possible=True, errors=[...]` | ⚠️ "Limpieza completada con errores de temporales: N elementos eliminados. Respaldo conservado: [errores]. La restauración es posible." |
| **Fallo creación/verificación backup** | `False` | `items_removed=0, backup_available=False, restoration_possible=False, errors=[...]` | ❌ "Limpieza abortada: [message]. No se creó respaldo. Base de datos original intacta." |
| **Fallo limpieza + restauración verificada** | `False` | `items_removed=0, backup_available=False, restoration_possible=False, errors=[...]` | ❌ "Limpieza falló: [message]. Base de datos restaurada y verificada. Respaldo eliminado." |
| **Fallo limpieza + restauración fallida** | `False` | `items_removed=0, backup_available=True, restoration_possible=True, errors=[...]` | ❌ "Limpieza falló: [message]. Restauración no disponible. Respaldo válido conservado en [archivo]." |
| **Fallo limpieza + restauración no verificada** | `False` | `items_removed=0, backup_available=True, restoration_possible=True, errors=[...]` | ⚠️ "Limpieza falló: [message]. Restauración no verificada. Respaldo válido conservado en [archivo]." |
| **Sin datos derivados (idempotente)** | `True` | `items_removed=0, backup_available=False, restoration_possible=False, errors=[]` | ℹ️ "No había datos derivados que eliminar. La base de datos ya estaba limpia." |
| **Resultado sin DTO (`data=None`)** | `False` | `None` | ❌ "Error: [message]. [error si existe]. No hay información de estado del respaldo." |

---

## 5. Tratamiento de `data=None`

### 5.1 Cuándo ocurre
- Errores tempranos antes de construir DTO (ej. `BackupError` en verificación previa).
- Excepciones inesperadas capturadas en `_run_maintenance` → `_job_queue.put(("error", str(e)))`.

### 5.2 Comportamiento GUI

```python
def _display_cleanup_result(self, result: OperationResult):
    # 1. Verificar success
    if not result.success:
        self._show_cleanup_error(result)
        return
    
    # 2. Verificar data
    if not result.data:
        self.maintenance_result.insert("1.0", 
            f"Operación: clean_derived_data\n"
            f"Estado: Éxito\n\n"
            f"Detalle: {result.message}\n"
            f"Advertencia: No hay información detallada de respaldo disponible."
        )
        return
    
    # 3. Extraer campos DTO (con defaults seguros)
    dto_data = result.data
    items = dto_data.get("items_removed", 0)
    backup_avail = dto_data.get("backup_available", False)
    restore_possible = dto_data.get("restoration_possible", False)
    errors = dto_data.get("errors", [])
    
    # 4. Presentar según matriz
    # ... (ver sección 4.2)
```

### 5.3 Principios
1. **Nunca** acceder a `result.data["campo"]` sin verificar `result.data is not None`.
2. **Siempre** usar `.get()` con defaults para campos DTO.
3. **No inferir** éxito solo porque exista DTO; verificar `result.success`.
4. **No inferir** fracaso solo porque `errors` no esté vacía; `success` es la señal.
5. **Mantener** `result.error` visible para diagnóstico técnico.

---

## 6. Mensajes propuestos (Español)

### 6.1 Confirmación
- **Título:** `Confirmar limpieza de datos derivados`
- **Ver sección 2.2** para cuerpo completo.

### 6.2 Resultados

| Situación | Mensaje principal (status_label) | Detalle (maintenance_result) |
|---|---|---|
| Éxito, respaldo eliminado | `Limpieza completada` | `Limpieza de datos derivados:\n  Elementos eliminados: N\n  Respaldo: Eliminado tras verificación exitosa\n  Restauración: No disponible (respaldo eliminado)` |
| Éxito, respaldo conservado | `Limpieza completada con advertencias` | `Limpieza de datos derivados:\n  Elementos eliminados: N\n  Respaldo: Conservado (error al eliminar temporales)\n  Restauración: Posible\n  Errores: [lista]` |
| Fallo creación backup | `Error: Limpieza abortada` | `Error en clean_derived_data:\n  No se pudo crear el respaldo.\n  Base de datos original intacta.\n  Causa: [error]` |
| Fallo verificación backup | `Error: Limpieza abortada` | `Error en clean_derived_data:\n  El respaldo no pasó la verificación de integridad.\n  Base de datos original intacta.\n  Respaldo conservado para inspección.` |
| Fallo limpieza + restauración OK | `Error: Limpieza falló, BD restaurada` | `Error en clean_derived_data:\n  La limpieza falló y se restauró la base de datos.\n  Restauración verificada (integridad, claves, contenido).\n  Respaldo eliminado.\n  Causa original: [error]` |
| Fallo limpieza + restauración fallida | `Error: Limpieza falló, restauración no disponible` | `Error en clean_derived_data:\n  La limpieza falló y la restauración no fue posible.\n  Respaldo válido conservado en: [archivo]\n  Causa original: [error]` |
| Fallo limpieza + restauración no verificada | `Advertencia: Limpieza falló, restauración no verificada` | `Error en clean_derived_data:\n  La limpieza falló; la restauración no pudo verificarse.\n  Respaldo válido conservado en: [archivo]\n  Causa: [error]` |
| Sin datos derivados | `Limpieza completada` | `Limpieza de datos derivados:\n  No había datos derivados que eliminar.\n  La base de datos ya estaba limpia.` |
| `data=None` (error temprano) | `Error: [message]` | `Error en clean_derived_data:\n  [message]\n  Código: [error]\n  No hay información de estado del respaldo disponible.` |
| Excepción hilo | `Error inesperado` | `Error inesperado durante la limpieza:\n  [excepción]\n  Controles restaurados.` |

### 6.3 Cancelación
- **Diálogo:** Sin mensaje adicional; simplemente no ejecuta.
- **Status:** `Listo` (sin cambios).

---

## 7. Diseño de concurrencia

### 7.1 Restricciones
- Una sola operación de mantenimiento a la vez.
- `clean_derived_data` es **destructiva** → requiere confirmación.
- `validate_engine` y `reindex_collection` son **solo lectura / no destructivas** (reindex_collection tiene su propio backup interno) → no requieren confirmación GUI.

### 7.2 Implementación

```python
# En MainWindow.__init__
self._maintenance_running: bool = False
self._maintenance_operation: Optional[str] = None

# En _run_maintenance
def _run_maintenance(self, operation: str, confirmed: bool = False):
    # 1. Verificar estado
    if not self.adapter:
        return
    if self._maintenance_running:
        self._show_error("Operación en curso. Espere a que finalice.")
        return
    
    # 2. Confirmación para operaciones destructivas
    if operation == "clean_derived_data" and not confirmed:
        if not self._confirm_cleanup():
            return
    
    # 3. Marcar ejecución
    self._maintenance_running = True
    self._maintenance_operation = operation
    
    # 4. Deshabilitar TODOS los botones de mantenimiento
    self.btn_validate.configure(state="disabled")
    self.btn_reindex.configure(state="disabled")
    self.btn_clean.configure(state="disabled")
    
    # 5. Ejecutar en hilo
    # ... existing code ...
    # El flag _maintenance_running se limpia en _display_maintenance_result (finally)
```

### 7.3 Recuperación garantizada

```python
def _display_maintenance_result(self, data: tuple):
    try:
        # ... existing presentation logic ...
    finally:
        # SIEMPRE se ejecuta, incluso si hay excepción en presentación
        self._maintenance_running = False
        self._maintenance_operation = None
        self.btn_validate.configure(state="normal")
        self.btn_reindex.configure(state="normal")
        self.btn_clean.configure(state="normal")
```

---

## 8. Archivos previstos para Bloque 3

| Archivo | Cambio | Justificación |
|---|---|---|
| `src/tech_cyan/ui/main_window.py` | **Principal** — Añadir `_confirm_cleanup()`, `_on_cleanup_requested()`, `_display_cleanup_result()`, flag `_maintenance_running`, modificar callback `btn_clean`, `_run_maintenance` (parámetro `confirmed`), `_display_maintenance_result` (rama `clean_derived_data` + `finally` para recuperación botones) | Toda la lógica de integración GUI reside aquí |
| `docs/audits/F4_1_BLOCK_3_GUI_INTEGRATION_IMPLEMENTATION.md` | Nuevo — Informe de implementación | Trazabilidad obligatoria |

**No se prevén cambios en:**
- `vendor/document_engine/` (motor ya completo)
- `models.py` (DTO ya normalizado)
- Otros archivos GUI

---

## 9. Casos de prueba para Bloque 5 (Integración)

| ID | Preparación | Acción | Resultado esperado | Criterio PASS |
|---|---|---|---|---|
| **GUI-01** | App iniciada, `btn_clean` habilitado | Clic `btn_clean` → Cancelar | Diálogo mostrado; Adapter **no** invocado; `btn_clean` habilitado | No thread creado; `_job_queue` sin `maintenance_result` |
| **GUI-02** | App iniciada | Clic `btn_clean` → Confirmar → Éxito Adapter (mock) | Thread creado; `_maintenance_running=True`; botones disabled; resultado mostrado con campos DTO | `items_removed`, `backup_available`, `restoration_possible`, `errors` visibles |
| **GUI-03** | App iniciada | Clic `btn_clean` → Confirmar → Fallo creación backup (mock) | Resultado muestra "Limpieza abortada", `backup_available=False`, BD intacta | Mensaje coincide matriz 4.2 |
| **GUI-04** | App iniciada | Clic `btn_clean` → Confirmar → Fallo limpieza + restauración OK (mock) | Resultado muestra "BD restaurada y verificada", `backup_available=False` | Mensaje coincide matriz 4.2 |
| **GUI-05** | App iniciada | Clic `btn_clean` → Confirmar → Fallo limpieza + restauración fallida (mock) | Resultado muestra "Restauración no disponible", `backup_available=True`, archivo respaldo indicado | Mensaje coincide matriz 4.2 |
| **GUI-06** | App iniciada | Clic `btn_clean` → Confirmar → Excepción en Adapter (mock) | `_show_error` llamado; controles restaurados (`_maintenance_running=False`) | Botones `normal`; status "Error inesperado" |
| **GUI-07** | Operación en curso (`_maintenance_running=True`) | Clic `btn_clean` / `btn_validate` / `btn_reindex` | Ninguna nueva operación iniciada; mensaje "Operación en curso" | `_run_maintenance` retorna early |
| **GUI-08** | App iniciada | Doble clic rápido en `btn_clean` (antes de confirmación) | Solo un diálogo mostrado | Flag o lógica previene segundo diálogo |
| **GUI-09** | App iniciada | `validate_engine` / `reindex_collection` durante limpieza | Bloqueados hasta finalizar limpieza | Botones disabled durante `_maintenance_running` |
| **GUI-10** | App iniciada | `data=None` en resultado (mock error temprano) | Mensaje usa `result.message` y `result.error`; no accede a DTO | Sin `AttributeError`/`KeyError`; mensaje informativo |
| **GUI-11** | App iniciada | Cancelación en diálogo confirmación | Adapter no invocado; thread no creado | `_job_queue` sin entrada `maintenance_result` |
| **GUI-12** | Regresión | `validate_engine` y `reindex_collection` siguen funcionando | Presentación correcta de sus campos específicos | Sin regresión visual/funcional |

**Nota:** Tests GUI-01 a GUI-11 requieren mock de `DocumentEngineAdapter`. Se recomienda usar `unittest.mock.patch` sobre `MainWindow.adapter` en tests headless (sin bucle principal completo) o con `pytest-qt`/`customtkinter` testing utilities.

---

## 10. Riesgos y limitaciones

| Riesgo | Severidad | Mitigación |
|---|---|---|
| Diálogo modal bloquea hilo principal | MEDIUM | Usar `CTkMessagebox` (no bloqueante) o `CTkToplevel` con `wait_window()` en hilo principal; callback no bloquea |
| `_maintenance_running` race condition | LOW | Flag atómico en hilo principal (GUI es single-threaded para widgets); `_run_maintenance` solo llamado desde hilo principal |
| Mock de Adapter incompleto en tests | MEDIUM | Definir `MockAdapter` con todos los métodos de mantenimiento retornando `OperationResult` controlados |
| `data=None` no manejado en presentación | HIGH | Código defensivo: `if result.data:` antes de acceder; `.get()` con defaults |
| Usuario cierra ventana durante operación | LOW | `on_closing` llama `adapter.close()`; thread daemon muere con proceso |
| Presentación `backup_available=True` malinterpretada como "restauración hecha" | MEDIUM | Mensajes explícitos: "Respaldo disponible para eventual recuperación" ≠ "Restauración realizada" |

---

## 11. Decisiones pendientes de autorización

| Decisión | Opciones | Recomendación |
|---|---|---|
| Tipo de diálogo confirmación | `CTkMessagebox` (simple) vs `CTkToplevel` personalizado (rico) | `CTkMessagebox` si soporta 2 botones + texto multilínea; sino `CTkToplevel` |
| Mostrar nombre archivo respaldo en errores | Sí (útil para diagnóstico) vs No (exposición interna) | **Sí** — el DTO no incluye nombre, pero el Adapter lo tiene en `backup_path.name`; requeriría extender DTO o pasar en `message` |
| Progreso real durante limpieza | Requiere cambios en Adapter (emitir `job_progress`) | **No en Bloque 3** — mantener `progress_bar` indeterminado/estático; evaluar en F4-1 Bloque 4 |
| Extender DTO con `backup_path` | Requiere cambio en `models.py` y Adapter | **No** — fuera de alcance F4-1; el `message` ya incluye nombre archivo en casos de error |

---

## 12. Dictamen final

### ✅ READY_FOR_F4_1_BLOCK_3

**Justificación:**
1. **Código real inspeccionado:** Firmas, contratos, flujo de threads, queue, presentación — todo verificado contra archivos actuales.
2. **Confirmación diseñada:** Diálogo modal con 5 puntos requeridos, resultados Cancelar/Confirmar definidos.
3. **Prevención doble ejecución:** Flag `_maintenance_running` + deshabilitación botones + early return.
3. **Ciclo de vida controles:** Máquina de estados completa con recuperación garantizada en `finally`.
4. **Presentación DTO:** Basada exclusivamente en 4 campos reales; matriz de 8 casos cubierta; `data=None` manejado.
5. **Sin equivalencias falsas:** `backup_available` ≠ restauración; mensajes respetan limitación del DTO.
6. **Cambios mínimos:** Solo `main_window.py` (métodos nuevos + modificaciones puntuales); motor intacto.
7. **Pruebas definidas:** 12 casos concretos con criterios PASS/FAIL.
8. **Riesgos documentados:** Con mitigaciones.

**Condiciones para proceder a Bloque 3:**
- Autorización expresa del usuario.
- Decisión sobre tipo de diálogo (`CTkMessagebox` vs `CTkToplevel`).
- No habilitar `btn_clean` hasta tests de integración (Bloque 5).

---

## 13. Confirmaciones de cierre de Bloque 2

- ✅ HEAD verificado: `dfc960715f71c6c067c5f523d30d4615d75fca35`
- ✅ Código real inspeccionado (`main_window.py`, `models.py`, `document_engine_adapter.py`)
- ✅ Firmas y contratos documentados
- ✅ Flujo de confirmación definido (diálogo, textos, botones, resultados)
- ✅ Máquina de estados de controles diseñada (flag `_maintenance_running`, `finally`)
- ✅ Presentación DTO con campos reales (sin `detail`)
- ✅ Matriz de resultados (8 casos) y tratamiento `data=None`
- ✅ Mensajes en español propuestos
- ✅ Diseño de concurrencia (un mantenimiento a la vez, flag, recuperación)
- ✅ Archivos para Bloque 3 identificados (solo `main_window.py`)
- ✅ 12 casos de prueba futuros definidos
- ✅ Riesgos y limitaciones documentados
- ✅ **Ningún archivo modificado** durante este bloque
- ✅ Estado Git final: solo untracked preexistentes + nuevo informe

---

*Fin del documento de diseño — F4-1 Bloque 2 — 2026-11-30*