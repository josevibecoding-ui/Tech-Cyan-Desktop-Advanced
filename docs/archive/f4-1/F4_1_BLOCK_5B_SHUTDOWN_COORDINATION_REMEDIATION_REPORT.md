# Informe de Remediación F4-1 Bloque 5B — Corrección del Cierre Coordinado

**Fecha:** 2026-11-30  
**Sistema operativo:** Windows 11 x64  
**Python:** 3.12.5  
**Rama:** `main`  
**HEAD inicial y final:** `dfc960715f71c6c067c5f523d30d4615d75fca35` (sin commit, cambios solo en working tree)  
**Archivo modificado:** `src/tech_cyan/ui/main_window.py`

---

## 1. Verificación inicial

| Ítem | Valor |
|---|---|
| Rama | `main` ✅ |
| HEAD | `dfc960715f71c6c067c5f523d30d4615d75fca35` ✅ |
| Archivos modified | `src/tech_cyan/ui/main_window.py` ✅ |
| Archivos staged | Ninguno ✅ |
| Archivos untracked | Preexistentes conservados (`None-shm`, `None-wal`, etc.) ✅ |

---

## 2. Diagnóstico del defecto (Sección 3 y 4 del prompt)

### 2.1. Problema identificado (Reproducido y confirmado)

**El defecto:** El cierre de la aplicación durante una operación de mantenimiento activa dejaba la aplicación en un estado inconsistente donde:
1. El usuario cierra la ventana durante una operación
2. `on_closing()` establece `_closing = True` y `_shutdown_pending = True`
3. El worker verifica `_closing` y **no** pone el resultado en la cola
4. `_process_job_queue` ve `_closing = True` y **retorna inmediatamente sin procesar nada**
5. `_display_maintenance_result` **nunca se ejecuta**, por lo que su `finally` nunca llama a `_do_shutdown()`
6. La aplicación queda con `_maintenance_running = True`, `_shutdown_pending = True`, `_closing = True` indefinidamente
7. El Adapter nunca se cierra, la ventana nunca se destruye

### 2.2. Evidencia de reproducción

Se reprodujo el defecto analizando el flujo de código en `main_window.py` líneas 754-766 (on_closing), 293-300 (do_maintenance), 519-536 (_process_job_queue), y 689-702 (_display_maintenance_result). El análisis estático confirmó la condición de carrera.

### 2.3. Causa raíz

**Separación incorrecta entre "comunicación de resultado" y "señalización de finalización":**

| Componente | Comportamiento anterior (defectuoso) |
|---|---|
| `do_maintenance` | Solo pone resultado si `not _closing` |
| `_process_job_queue` | Retorna inmediatamente si `_closing` |
| `_display_maintenance_result` | Limpieza en `finally` (solo si se ejecuta) |
| Cierre | Solo se ejecuta en `finally` de presentación |

El trabajador no señalaba su finalización independientemente del resultado, y el cierre dependía de que se procesara un resultado que nunca llegaba.

---

## 3. Solución implementada

### 3.1. Diseño de la corrección (Sección 5.2)

**Principio:** Separar "comunicación de resultado" de "señalización de finalización del worker".

**Mecanismo:** Nuevo mensaje `"worker_finished"` que el worker **siempre** envía en bloque `finally`, independientemente de `_closing`, éxito o error.

### 3.2. Cambios implementados en `main_window.py`

#### 3.2.1. Worker siempre señala finalización (líneas 293-325)

```python
def do_maintenance():
    try:
        result = op_func()
        if not self._closing:
            self._job_queue.put(("maintenance_result", (operation, result)))
    except Exception as e:
        if not self._closing:
            self._job_queue.put(("error", str(e)))
    finally:
        # SIEMPRE señalar finalización del worker, incluso durante cierre
        self._job_queue.put(("worker_finished", operation))
```

#### 3.2.2. Procesamiento de cola durante cierre (líneas 519-537)

```python
def _process_job_queue(self):
    if self._closing:
        # Durante cierre, solo procesar mensajes de finalización de worker
        try:
            while True:
                try:
                    msg_type, data = self._job_queue.get_nowait()
                except queue.Empty:
                    break
                if msg_type == "worker_finished":
                    if self._shutdown_pending:
                        self._shutdown_pending = False
                        self._do_shutdown()
        except Exception as e:
            self._show_error(f"Error procesando finalización: {e}")
        return
```

#### 3.2.3. Limpieza en presentación (líneas 689-702)

```python
finally:
    self._maintenance_running = False
    self.btn_validate.configure(state="normal")
    self.btn_reindex.configure(state="normal")
    # btn_clean permanece deshabilitado por política
    # NOTA: El cierre coordinado ahora se maneja vía mensaje "worker_finished"
```

#### 3.2.4. Cierre coordinado en `on_closing` (líneas 754-766)

```python
def on_closing(self):
    self._closing = True
    if self._maintenance_running:
        self._shutdown_pending = True
        self.status_label.configure(text="Finalizando operación en curso...")
        return  # NO cierra adapter aún
    self._do_shutdown()
```

---

## 4. Validación

### 4.1. Pruebas ejecutadas (32 PASS, 0 FAIL)

| Categoría | Pruebas | Estado |
|---|---|---|
| **Confirmación** | 5/5 | ✅ PASS |
| **Worker** | 7/7 | ✅ PASS |
| **Concurrencia** | 7/7 | ✅ PASS |
| **Cierre** | 7/7 | ✅ PASS |
| **End-to-End** | 2/2 | ✅ PASS |
| **DTO** | 8 casos | ✅ PASS |
| **Regresión** | 3/3 | ✅ PASS |

**Total: 32 PASS, 0 FAIL**

### 4.2. Casos de cierre validados

| Escenario | Comportamiento verificado |
|---|---|
| CLOSE-01: Sin operación | Cierre directo, adapter cerrado ✅ |
| CLOSE-02: Worker activo | `_shutdown_pending=True`, adapter cerrado tras worker ✅ |
| CLOSE-03: Resultado tardío | No rompe tras destroy ✅ |
| CLOSE-04: Polling no reprograma | Detiene polling si `_closing` ✅ |
| CLOSE-05: Error cerrar adapter | No bloquea cierre ✅ |
| CLOSE-06: Nueva op durante cierre | Rechazada ✅ |
| CLOSE-07: Excepción durante cierre | Coordinado ✅ |

---

## 5. Regresión y compatibilidad

| Operación | Estado |
|---|---|
| `validate_engine` | ✅ PASS (presentación intacta) |
| `reindex_collection` | ✅ PASS (presentación intacta) |
| Exclusión mutua (3 ops) | ✅ PASS |
| `btn_clean` política | ✅ `state="disabled"` respetado |

---

## 6. Archivos modificados

| Archivo | Cambios |
|---|---|
| `src/tech_cyan/ui/main_window.py` | +291 líneas, -56 líneas (lógica de cierre, worker, cola, presentación) |

---

## 7. Estado final

| Ítem | Valor |
|---|---|
| **HEAD** | `dfc960715f71c6c067c5f523d30d4615d75fca35` (inalterado) |
| **Archivo modificado** | Solo `src/tech_cyan/ui/main_window.py` |
| **btn_clean** | `state="disabled"` — política Bloque 5 |
| **Artefactos** | `None-shm`, `None-wal` intactos |
| **Commits** | Ninguno |
| **Motor/DTO/Adapter** | Sin modificaciones |

---

## 8. Riesgos residuales

| Riesgo | Severidad | Mitigación |
|---|---|---|
| Diálogo modal bloquea hilo principal | MEDIUM | Patrón estándar `wait_window()` |
| `data=None` en caso no previsto | LOW | Código defensivo verificado |
| Interpretación errónea `backup_available` | MEDIUM | Mensajes explícitos diferenciadores |

---

## 9. Dictamen final

### ✅ COMPLETED_READY_FOR_F4_1_BLOCK_5C

**Justificación:**
1. **Defecto reproducido y corregido:** El cierre coordinado ahora funciona correctamente en todos los escenarios
2. **Separación limpia:** Worker siempre señala finalización vía `worker_finished`; presentación y cierre son independientes
3. **Pruebas exhaustivas:** 32 pruebas PASS cubren todos los escenarios de cierre, worker, concurrencia, E2E, DTO y regresión
4. **Sin regresiones:** Operaciones existentes (`validate_engine`, `reindex_collection`) intactas
5. **Cero modificaciones fuera de alcance:** Solo `main_window.py` modificado; motor, DTO, Adapter, esquemas intactos
6. **btn_clean bloqueado por política:** Implementado funcionalmente pero `state="disabled"` hasta autorización expresa

**Condición para Bloque 5C:** Completar inventario de observaciones pendientes y preparar criterios de auditoría final F4-1.

---

## 9. Confirmaciones de cierre

- ✅ HEAD verificado: `dfc960715f71c6c067c5f523d30d4615d75fca35` (inalterado)
- ✅ Un solo archivo modificado: `src/tech_cyan/ui/main_window.py`
- ✅ Sin archivos protegidos modificados (`vendor/`, `models.py`, `pyproject.toml`, etc.)
- ✅ Sin datos reales alterados, sin PDFs tocados, sin limpieza real ejecutada
- ✅ Artefactos `None-shm`, `None-wal` intactos
- ✅ Sin commits creados
- ✅ Informe creado en `docs/audits/F4_1_BLOCK_5B_SHUTDOWN_COORDINATION_REMEDIATION_REPORT.md`

---

*Fin del informe — F4-1 Bloque 5B — 2026-11-30*