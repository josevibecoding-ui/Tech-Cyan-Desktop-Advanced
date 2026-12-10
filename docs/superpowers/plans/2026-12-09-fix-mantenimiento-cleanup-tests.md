# Corrección de pruebas de Mantenimiento (limpiar datos derivados) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dejar en verde las 27 pruebas del flujo «Mantenimiento → Limpiar datos derivados» que fallan porque los dobles de test están desincronizados del contrato real (historial de operaciones y tupla de resultado de 4 elementos), verificado con la suite completa `scripts/tests/`.

**Architecture:** El fallo no está en la vista Mantenimiento del producto (el log de producción recorre el flujo completo sin errores: `dist/TechCyanDesktop/logs/tech_cyan.log:89-94`), está en los dobles de test de `scripts/tests/`: (a) los dobles `MainWindow.__new__(MainWindow)` no definen `history_service`, por lo que el acceso cae en `tkinter.Misc.__getattr__` → `self.tk` → recursión infinita; (b) el shim `f4_1_compat.display_result` y dos encolados directos envían tuplas de 3 elementos mientras `_display_maintenance_result` desempaqueta 4; (c) `test_history_p3.py` usa el retorno booleano de `SettingsService.add_operation_history` como si fuera un `operation_id`. El plan alinea los dobles con el contrato real, centraliza el doble de `history_service` en el shim compartido y corrige el contrato de estado de `HistoryService` (los Review Focus 1-4).

**Tech Stack:** Python 3.12, pytest 9.2, tkinter/customtkinter (dobles headless), `unittest.mock`, SQLite (motor vendor `documental`).

**Spec:** `AGENTS.md` (§ Flujo de trabajo, § Evitar alucinaciones, § Fronteras), `TESTS.md`, `BACKEND.md`; evidencia de campo en `dist/TechCyanDesktop/logs/tech_cyan.log:89-94` (confirmación → `LIMPIEZA CONFIRMADA` → `clean_derived_data` → `Backup verificado OK: ...documents.bak_1796837085` → navegación a historial → cierre limpio).

## Global Constraints

- Idioma español en informes y commits; PowerShell 7; rutas relativas al repo (nunca `C:\Users\<nombre>\...`).
- Los tests usan solo `tmp_path` y PDFs sintéticos; nunca contra la colección real de `dist/TechCyanDesktop/database/`.
- Todo test nuevo lleva `@pytest.mark.isolated` y aserciones `assert` reales (no se usa la convención `result(...)` de `test_f4_0_cleanup*.py`, que no falla el pytest).
- No se debilita ni se elimina ninguna aserción existente.
- Sin dependencias nuevas, sin cambios arquitectónicos, PDFs originales solo lectura.
- Alcance de ficheros: solo `scripts/tests/**` y `src/tech_cyan/history_service.py`. No se modifica `src/tech_cyan/ui/main_window.py` (su contrato de 4 elementos es el correcto) ni `vendor/` (ver § Hallazgos fuera de alcance).
- No commits sin autorización expresa del usuario (AGENTS.md § Flujo de trabajo).
- Se reportan solo pruebas realmente ejecutadas, con su resultado.
- Doble identidad de módulo: todo parche o import nuevo debe usar `tech_cyan.ui.main_window` (identidad de paquete), nunca el alias top-level `main_window`.

## Review Focus

1. **Cancelación de una limpieza en curso** (el usuario cierra la app o cancela mientras corre `clean_derived_data`): la operación del historial debe quedar en `failed` y conservar el mensaje «Operación cancelada»; hoy el mensaje se descarta y `errors_json` se guarda como texto JSON, no como lista. → Task 4.
2. **Resultado fallido de la limpieza** (`result.success=False`): la operación debe quedar en `failed`, no en `completed`; hoy `mark_operation_completed` ignora el parámetro `success`. → Task 4.
3. **Mensaje de error con acentos y salto de línea** («Error: disco lleno\nRevise el espacio»): `errors` debe persistirse como lista JSON y releerse sin truncarse ni corromperse. → Task 4.
4. **Motivo real de un fallo** (`result_summary`): la vista Historial debe poder mostrar por qué falló la operación; hoy el resumen se fija a la cadena genérica «Falló» y el mensaje original se pierde. → Task 4.
5. **Resultado encolado sin `operation_id`** (tupla de 4 con `op_id=None`): la presentación no debe lanzar `TypeError` al desempaquetar la tupla. → Task 1.

---

## Estado actual y cifras verificadas

**Estado: EJECUTADO** (modo Native, opción A). El fix está aplicado y commiteado en la rama `adjustments` sobre el baseline `7d31776`:

| Commit | Tarea | Contenido |
|---|---|---|
| `26637af` | Task 1 | Shim `display_result` normaliza la tupla a 4 elementos + 2 encolados directos corregidos |
| `f565753` | Task 2 | `history_service_stub()` en el shim + inyección en los 4 dobles de `MainWindow` |
| `88e2029` | Task 3 | `operation_id` explícito en el ciclo de limpieza de datos derivados |
| `3c0ed3b` | Task 4 | `HistoryService` propaga `success` y normaliza `errors` + 3 tests nuevos |
| — | Task 5 | Verificación de regresión (sin cambios de código) |

| Medición | Baseline HEAD (`7d31776`) | Con el fix | Fuente |
|---|---|---|---|
| Suite completa `scripts/tests/` | 37 failed / 463 passed (500 tests) | 10 failed / 493 passed (503 tests) | `python -m pytest scripts/tests/ -q --tb=no` |
| Suites en alcance (6 ficheros) | 27 failed | **140 passed / 0 failed** | pytest sobre los 6 ficheros |
| Fallos restantes | — | 10 (todos fuera de alcance, ver § final) | listado de `short test summary info` |

Para reejecutar el plan desde el baseline: `git checkout 7d31776 -- scripts/tests src/tech_cyan/history_service.py`.

---

### Task 1: Normalizar la tupla de resultado de mantenimiento en el shim compartido

**Files:**
- Modify: `scripts/tests/f4_1_compat.py:40-48` (`display_result`)
- Modify: `scripts/tests/test_ra01_ra02_deterministic.py:1008` y `:1025` (encolados directos en `_job_queue`)
- Test: `scripts/tests/test_f4_1_block_4_lifecycle.py` (T16, T30, T31, T33), `scripts/tests/test_ra01_ra02_deterministic.py::test_b3r4_flags_cleanup_on_success_error_close`

**Interfaces:**
- Consumes: `MainWindow._display_maintenance_result(self, data: tuple)` — `data` es siempre `(operation, display_name, result, op_id)`; `MainWindow._process_job_queue` entrega `data` sin transformar.
- Produces: `f4_1_compat.display_result(obj, data) -> None` acepta tuplas de 2, 3 o 4 elementos y entrega siempre 4 elementos a `_display_maintenance_result`; `op_id=None` cuando no existe.

- [ ] **Step 1: Reproducir el fallo de contrato**

Run: `python -m pytest scripts/tests/test_f4_1_block_4_lifecycle.py -q --tb=line`
Expected: fallos con `ValueError: not enough values to unpack (expected 4, got 3)` en `src/tech_cyan/ui/main_window.py:1735`.

- [ ] **Step 2: Normalizar la tupla en `display_result`**

En `scripts/tests/f4_1_compat.py`, sustituir el cuerpo de `display_result` por:

```python
def display_result(obj, data):
    """Contrato antiguo -> `_display_maintenance_result` real (tupla de 4)."""
    if len(data) == 2:
        operation, result = data
        data = (operation, DISPLAY_NAMES.get(operation, operation), result, None)
    elif len(data) == 3:
        operation, display_name, result = data
        data = (operation, display_name, result, None)
    return MainWindow._display_maintenance_result(obj, data)
```

- [ ] **Step 3: Corregir los dos encolados directos**

En `scripts/tests/test_ra01_ra02_deterministic.py`, las líneas 1008 y 1025 pasan por `_job_queue` sin pasar por el shim, así que deben llevar los 4 elementos:

```python
    obj._job_queue.put(("maintenance_result", ("clean_derived_data", "Limpieza", mock_result, None)))
```

- [ ] **Step 4: Ejecutar para verificar que el `ValueError` desapareció**

Run: `python -m pytest scripts/tests/test_f4_1_block_4_lifecycle.py scripts/tests/test_ra01_ra02_deterministic.py -q --tb=line`
Expected: ningún `ValueError`; los `RecursionError` de la Task 2 siguen presentes (son su objeto).

- [ ] **Step 5: Commit**

```bash
git add scripts/tests/f4_1_compat.py scripts/tests/test_ra01_ra02_deterministic.py
git commit -m "test: normalizar la tupla de resultado de mantenimiento a 4 elementos"
```

---

### Task 2: Inyectar `history_service` en los dobles de `MainWindow`

**Files:**
- Modify: `scripts/tests/f4_1_compat.py` (nueva función `history_service_stub()`)
- Modify: `scripts/tests/test_f4_1_block_4_lifecycle.py:272` (`make_app`, diccionario `__dict__.update`)
- Modify: `scripts/tests/test_f4_1_shutdown_real.py:186` (`make_app`, diccionario `__dict__.update`)
- Modify: `scripts/tests/test_f4_1_block5_stabilization.py:116` (`bare_app`, diccionario `__dict__.update`) + import de `f4_1_compat`
- Modify: `scripts/tests/test_ra01_ra02_deterministic.py:908` (`make_mock_mainwindow`, diccionario `default_flags`) + import de `f4_1_compat`
- Test: los 4 ficheros anteriores

**Interfaces:**
- Consumes: `MainWindow._run_maintenance` invoca sobre `self.history_service`: `add_operation_history(operation_id=, operation_type=, display_name=, provider_mode=)`, `mark_operation_running(op_id)`, `mark_operation_completed(op_id, success=, result_summary=, items_processed=, ocr_pages=)` y `mark_operation_failed(op_id, error_code, errors)`.
- Produces: `f4_1_compat.history_service_stub() -> Mock` — doble único con esos 4 métodos configurados para devolver `True`; los 4 dobles de `MainWindow` incluyen la clave `"history_service"` en su `__dict__` (imprescindible: fuera de `__dict__`, el acceso cae en `tkinter.Misc.__getattr__` y recursiona).

- [ ] **Step 1: Reproducir la recursión**

Run: `python -m pytest scripts/tests/test_f4_1_block_4_lifecycle.py -q --tb=line`
Expected: `RecursionError: maximum recursion depth exceeded` con origen en `src/tech_cyan/ui/main_window.py:1655` (`self.history_service.add_operation_history(...)`) y `tkinter/__init__.py:2433` (`__getattr__` → `self.tk`).

- [ ] **Step 2: Añadir el doble compartido al shim**

En `scripts/tests/f4_1_compat.py`, añadir:

```python
def history_service_stub():
    """Doble mínimo de `HistoryService` para los dobles de `MainWindow`."""
    from unittest.mock import Mock
    svc = Mock()
    svc.add_operation_history.return_value = True
    svc.mark_operation_running.return_value = True
    svc.mark_operation_completed.return_value = True
    svc.mark_operation_failed.return_value = True
    return svc
```

- [ ] **Step 3: Inyectar el doble en los 4 dobles de ventana**

En cada diccionario `__dict__.update({...})` / `default_flags` de `make_app` (block_4_lifecycle), `make_app` (shutdown_real), `bare_app` (block5_stabilization) y `make_mock_mainwindow` (ra01_ra02), añadir la clave justo después de `"adapter"`:

```python
        "history_service": compat.history_service_stub(),
```

- [ ] **Step 4: Importar el shim donde faltaba**

En `scripts/tests/test_f4_1_block5_stabilization.py` y `scripts/tests/test_ra01_ra02_deterministic.py` añadir `import f4_1_compat as compat` junto a los demás imports de `documental`/`tech_cyan` (los 4 ficheros ya añaden `scripts/tests` a `sys.path`, por lo que el import resuelve).

- [ ] **Step 5: Ejecutar para verificar**

Run: `python -m pytest scripts/tests/test_f4_1_block_4_lifecycle.py scripts/tests/test_f4_1_shutdown_real.py scripts/tests/test_f4_1_block5_stabilization.py scripts/tests/test_ra01_ra02_deterministic.py -q --tb=line`
Expected: 0 fallos en los 4 ficheros.

- [ ] **Step 6: Commit**

```bash
git add scripts/tests/f4_1_compat.py scripts/tests/test_f4_1_block_4_lifecycle.py scripts/tests/test_f4_1_shutdown_real.py scripts/tests/test_f4_1_block5_stabilization.py scripts/tests/test_ra01_ra02_deterministic.py
git commit -m "test: inyectar el doble de history_service en los dobles de MainWindow"
```

---

### Task 3: Corregir el uso de `operation_id` en el test del ciclo de limpieza

**Files:**
- Modify: `scripts/tests/test_history_p3.py:105` (`test_operation_markers`), `:118` (`op_id2` del mismo test), `:167` (`test_clean_derived_data_lifecycle`), `:113` y `:176` (llamadas a `mark_operation_completed`)
- Test: `scripts/tests/test_history_p3.py::TestSettingsService::test_operation_markers`, `scripts/tests/test_history_p3.py::TestCritical::test_clean_derived_data_lifecycle`

**Interfaces:**
- Consumes: `SettingsService.add_operation_history(operation_id: str, operation_type: str, display_name: str, **kwargs) -> bool` — acepta 3 posicionales, **devuelve `bool` y no genera el identificador**; el identificador lo aporta quien llama (igual que hace `MainWindow._generate_operation_id`).
- Produces: los tests generan su propio `operation_id` explícito y pasan `success`/`result_summary` por nombre en `mark_operation_completed`.

- [ ] **Step 1: Reproducir el fallo**

Run: `python -m pytest scripts/tests/test_history_p3.py -q --tb=line`
Expected: `assert None == 'running'` en las líneas 110 y 171 (el `True` booleano se usa como `operation_id` y `get_operation_status` no encuentra fila).

- [ ] **Step 2: Generar el `operation_id` en el test**

En `test_operation_markers`:

```python
        op_id = "op-test-markers-1"
        settings.add_operation_history(op_id, "scan", "Escanear")
```

```python
        op_id2 = "op-test-markers-2"
        settings.add_operation_history(op_id2, "clean", "Limpiar")
```

En `test_clean_derived_data_lifecycle`:

```python
        op_id = "op-test-clean-derived-1"
        settings.add_operation_history(op_id, "clean_derived", "Limpieza Datos Derivados")
```

- [ ] **Step 3: Pasar `success` y `result_summary` por nombre**

Las llamadas `settings.mark_operation_completed(op_id, "OK", items_processed=5)` y `settings.mark_operation_completed(op_id, "Completado", items_processed=0, ocr_pages=0)` colocaban el resumen en el parámetro `success` (posicional 2.º). Sustituir por:

```python
        settings.mark_operation_completed(op_id, success=True, result_summary="OK", items_processed=5)
```

```python
        settings.mark_operation_completed(op_id, success=True, result_summary="Completado", items_processed=0, ocr_pages=0)
```

- [ ] **Step 4: Ejecutar para verificar**

Run: `python -m pytest scripts/tests/test_history_p3.py -q --tb=line`
Expected: `7 passed` (antes: `2 failed`).

- [ ] **Step 5: Commit**

```bash
git add scripts/tests/test_history_p3.py
git commit -m "test: generar el operation_id explícito en el ciclo de limpieza de datos derivados"
```

---

### Task 4: Corregir el contrato de estado del historial (Review Focus 1-4)

**Files:**
- Modify: `src/tech_cyan/history_service.py:12` (import de `Union`), `:423-434` (`mark_operation_completed`), `:436-442` (`mark_operation_failed`)
- Test: `scripts/tests/test_history_p3.py` (2 tests nuevos dentro de `TestHistoryService`)

**Interfaces:**
- Consumes: `SettingsService.mark_operation_completed(operation_id, success=True, result_summary="Completado", items_processed=0, ocr_pages=0) -> bool` y `SettingsService.mark_operation_failed(operation_id, error_code, result_summary="Falló", items_processed=0, ocr_pages=0, warnings=None, errors=None) -> bool`.
- Produces: `HistoryService.mark_operation_completed(operation_id: str, success: bool = True, result_summary: str = "", items_processed: int = 0, ocr_pages: int = 0) -> bool` propaga `success`; `HistoryService.mark_operation_failed(operation_id: str, error_code: str, errors: Union[List[str], str]) -> bool` normaliza `errors` a lista y usa el primer error como `result_summary`.

**Por qué:** `MainWindow` llama 6 veces a `mark_operation_failed(op_id, código, mensaje)` pasando un **string** donde `HistoryService` espera `List[str]`, lo que hoy guarda `errors_json` como texto JSON (no lista) y pierde el mensaje en `result_summary`; y `mark_operation_completed` descarta `success`, por lo que un `success=False` se registra como `completed`.

- [ ] **Step 1: Escribir los tests que fallan**

Añadir en `scripts/tests/test_history_p3.py`, dentro de `class TestHistoryService`:

```python
    def test_operation_failed_acepta_mensaje_unico(self, temp_db):
        """Un mensaje suelto debe persistirse como lista de errores y como resumen."""
        history, settings, repo = temp_db
        op_id = history.start_operation("clean", "Limpiar Datos Derivados")
        history.mark_operation_failed(op_id, "CANCELLED", "Operación cancelada")
        detail = repo.get_operation_detail(op_id)
        assert detail["status"] == "failed"
        assert json.loads(detail["errors_json"]) == ["Operación cancelada"]
        assert detail["result_summary"] == "Operación cancelada"

    def test_operation_completed_propaga_success_false(self, temp_db):
        """success=False debe dejar la operación en 'failed', no en 'completed'."""
        history, settings, repo = temp_db
        op_id = history.start_operation("clean", "Limpiar Datos Derivados")
        history.mark_operation_completed(op_id, success=False, result_summary="Fallo")
        assert repo.get_operation_status(op_id) == "failed"
```

Y un tercer test que cubre el Review Focus 3 (mensaje con acento y salto de línea), en la misma clase:

```python
    def test_operation_failed_preserva_error_con_saltos(self, temp_db):
        """Un error multilínea debe persistirse como lista sin perder caracteres."""
        history, settings, repo = temp_db
        op_id = history.start_operation("clean", "Limpiar Datos Derivados")
        history.mark_operation_failed(op_id, "DISK_FULL", "Error: disco lleno\nRevise el espacio")
        detail = repo.get_operation_detail(op_id)
        assert json.loads(detail["errors_json"]) == ["Error: disco lleno\nRevise el espacio"]
        assert detail["result_summary"] == "Error: disco lleno\nRevise el espacio"
```

- [ ] **Step 2: Ejecutar para verificar que fallan**

Run: `python -m pytest scripts/tests/test_history_p3.py -q --tb=line`
Expected: FAIL en los 3 tests nuevos — `TypeError`/mensaje no serializado en `errors_json` y `status == "completed"` en el caso `success=False`.

- [ ] **Step 3: Propagar `success` en `mark_operation_completed`**

En `src/tech_cyan/history_service.py`, añadir `success=success,` al bloque `return self.settings.mark_operation_completed(...)`.

- [ ] **Step 4: Normalizar `errors` en `mark_operation_failed`**

En `src/tech_cyan/history_service.py`, sustituir el método por:

```python
    def mark_operation_failed(self, operation_id: str, error_code: str, errors: Union[List[str], str]) -> bool:
        """Marca operación como FAILED.

        Acepta una lista de errores o un mensaje único (las llamadas de la UI
        pasan el mensaje del error). El mensaje se conserva como `result_summary`
        y `errors` se persiste siempre como lista JSON.
        """
        if isinstance(errors, str):
            errors = [errors]
        return self.settings.mark_operation_failed(
            operation_id=operation_id,
            error_code=error_code,
            result_summary=errors[0] if errors else "Falló",
            errors=errors,
        )
```

Y ampliar el import de typing: `from typing import Any, Dict, List, Optional, Union`.

- [ ] **Step 5: Ejecutar para verificar que pasan**

Run: `python -m pytest scripts/tests/test_history_p3.py -q --tb=line`
Expected: `10 passed` (7 previos + 3 nuevos).

- [ ] **Step 6: Comprobar que no hay regresión en los consumidores del historial**

Run: `python -m pytest scripts/tests/test_history_p3.py scripts/tests/test_history_services.py scripts/tests/test_p6_historial_gui.py -q --tb=line`
Expected: `51 passed` (el `test_p6_historial_gui.py` llama `mark_operation_failed(op_id, "CANCELLED", ["User cancelled"])`, con lista, y debe seguir funcionando).

- [ ] **Step 7: Commit**

```bash
git add src/tech_cyan/history_service.py scripts/tests/test_history_p3.py
git commit -m "fix: propagar success y normalizar errors en el historial de operaciones"
```

---

### Task 5: Verificación de regresión de la suite completa

**Files:** ninguno (solo verificación)
**Test:** `scripts/tests/` completo

- [ ] **Step 1: Ejecutar la suite completa**

Run: `python -m pytest scripts/tests/ -q --tb=no`
Expected: `10 failed, 493 passed, 98 warnings` — los 10 fallos son exactamente los listados en § Hallazgos fuera de alcance (nombres identificables en el `short test summary info`). Cualquier fallo adicional indica una regresión de este plan.

- [ ] **Step 2: Ejecutar solo las suites en alcance**

Run: `python -m pytest scripts/tests/test_f4_1_block_4_lifecycle.py scripts/tests/test_f4_1_shutdown_real.py scripts/tests/test_f4_1_block5_stabilization.py scripts/tests/test_ra01_ra02_deterministic.py scripts/tests/test_f4_1_gui_integration.py scripts/tests/test_history_p3.py -q --tb=no`
Expected: `140 passed` (antes: `27 failed`).

- [ ] **Step 3: Confirmar que el árbol no arrastra artefactos de depuración**

Run: `Select-String -Path 'src\tech_cyan\ui\main_window.py','vendor\document_engine\src\documental\document_engine_adapter.py' -SimpleMatch '=== DEBUG'`
Expected: 0 coincidencias (la instrumentación de depuración no forma parte del fix).

---

## Hallazgos fuera de alcance (detectados durante el diagnóstico)

1. **10 fallos preexistentes con causa raíz ajena al flujo Mantenimiento** (ya estaban en HEAD; no los introduce este plan):
   - `test_b3_gui_integration.py` (7): `KeyError: 'documentos'` en `_switch_view` (`src/tech_cyan/ui/main_window.py:999`); `_refresh_documents` ya no existe (método renombrado); `_historial_confirmar_eliminar` → `_historial_confirmar_eliminar_busqueda`; `search_fts` vs `search_documents`; `TypeError: object of type 'Mock' has no len()`.
   - `test_history_p2.py` (2): `SettingsService` no expone `create_conversation_session` (API de sesiones de conversación, no de historial de operaciones).
   - `test_integration_adapter_bd.py` (1): `search_documents` no devuelve el DTO esperado.
2. **Sidecars huérfanos en la carpeta de la BD.** `_verify_backup_before_destructive` (`vendor/document_engine/src/documentual/document_engine_adapter.py:433-495`) borra solo el `.bak_<ts>` principal y deja los sidecars `-wal`/`-shm` que SQLite crea al abrir la copia: hay **15 pares huérfanos** en `dist/TechCyanDesktop/database/` (`documents.bak_<ts>-wal` y `-shm`, del 08/12 y 09/12), uno por cada ejecución de «limpiar datos derivados». El patrón correcto ya existe en `clean_derived_data.remove_backup_files` (`:2689-2707`). Requiere (a) autorización para modificar `vendor/` y (b) un test nuevo con `assert` real, porque `test_f4_0_cleanup.py` y `test_f4_0_cleanup_recovery.py` usan la convención `result(...)`, que no hace fallar el pytest. Propuesta de plan aparte.
3. **Doble identidad de módulo (trampa latente).** `scripts/tests/test_f4_1_gui_integration.py:20` y `scripts/tests/test_b3_gui_integration.py:24` añaden `src/tech_cyan/ui` a `sys.path` e importan `from main_window import MainWindow` (módulo top-level), mientras `f4_1_compat.py` importa `tech_cyan.ui.main_window` (módulo de paquete): son **dos clases distintas**, así que un `patch.object` sobre una no afecta a la otra. Hoy no provoca fallos (37/37 en verde en HEAD), pero invalida cualquier parche future sobre `MainWindow` en esos ficheros. Unificación pendiente: `from tech_cyan.ui.main_window import MainWindow` y retirar `src_ui` del `sys.path`.

## Self-Review Checklist

- [x] **Cobertura del spec**: los 27 fallos en alcance están cubiertos por Tasks 1-3 (contrato de tupla, `history_service` en los dobles, `operation_id` explícito); los Review Focus 1-4 por la Task 4 y el Review Focus 5 por la Task 1.
- [x] **Barrido de pasos**: cada paso indica fichero, cambio concreto y comando con resultado esperado; no quedan «TBD» ni cuerpos de función pendientes de decidir.
- [x] **Consistencia de tipos**: `display_result` produce siempre 4 elementos; `history_service_stub()` expone los 4 métodos que `_run_maintenance` invoca; `HistoryService.mark_operation_failed` acepta `Union[List[str], str]` y `mark_operation_completed` mantiene `success: bool = True`.
- [x] **Review Focus**: las 5 líneas tienen test asignado a una tarea concreta (4 en Task 4, 1 en Task 1).
- [x] **Proporción**: 5 tareas, 21 pasos; sin transcripción de código de producción más allá de las firmas y aserciones necesarias.

## Execution Recommendation

**Recommend Native** porque: las 5 tareas tocan 7 ficheros, el diseño ya está cerrado por las interfaces de cada bloque y el cambio es un parche quirúrgico sobre dobles de test más dos correcciones de contrato en un único servicio; el coste de un subagente por tarea (contexto nuevo, revisión independiente) no compensa el tamaño del diff.
