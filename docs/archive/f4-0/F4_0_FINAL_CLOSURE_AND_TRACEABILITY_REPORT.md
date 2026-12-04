# Informe de Auditoría Final F4-0 — Cierre, Trazabilidad y Consolidación de Evidencias

**Fase:** F4-0 — Implementación y estabilización de `clean_derived_data()`  
**Bloque:** 7 — Auditoría final de solo lectura  
**Fecha:** 2026-11-30  
**Entorno:** Windows 11 x64, PowerShell 7, Python 3.12.5  
**Rama:** `main`  
**HEAD de referencia y final:** `ae4e7319759a2d663150dd82d4f2f4fe007269fc` (sin cambios)

---

## 1. Identificación del entorno y metodología

| Elemento | Valor |
|---|---|
| Sistema operativo | Windows 11 x64 |
| Shell | PowerShell 7 |
| Python | 3.12.5 |
| Rama Git | `main` |
| Commit HEAD | `ae4e7319759a2d663150dd82d4f2f4fe007269fc` |
| Modo de auditoría | **Solo lectura** (ningún archivo `.py` modificado, ninguna prueba reejecutada, ningún commit) |
| Datos usados en ejecuciones históricas | Bases SQLite temporales, PDFs sintéticos, directorios aislados (`tempfile.mkdtemp`) |
| Acceso a colección real | **Ninguno** |
| Artefactos protegidos | `None-shm`, `None-wal` intactos en el working tree |

**Niveles de evidencia usados en este informe:**

- **REPORTADO** — resultado documentado por un bloque anterior.
- **REVISADO ESTÁTICAMENTE** — comprobado mediante lectura del estado actual del código.
- **REEJECUTADO** — prueba ejecutada realmente durante esta auditoría (no aplicable; ninguna prueba reejecutada).

---

## 2. Estado Git inicial y final (idénticos — auditoría de solo lectura)

```text
 M scripts/tests/test_f4_0_cleanup.py
 M scripts/tests/test_f4_0_cleanup_recovery.py
 M vendor/document_engine/src/documental/document_engine_adapter.py
 M vendor/document_engine/src/documental/models.py
?? INFORME_IMPLEMENTACION_F4_0.md
?? None-shm
?? None-wal
?? PROMPT_02_PLAN_DE_CORRECCION.md
?? _tmp_check_reindex2.py
?? docs/audits/F4_0_BACKUP_RECOVERY_REMEDIATION_REPORT.md
?? docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md
?? docs/audits/F4_0_CLEANUP_REMEDIATION_REPORT.md
?? docs/audits/F4_0_DTO_DEFAULT_NORMALIZATION_REPORT.md
?? docs/audits/F4_0_FINAL_CLOSURE_AUDIT.md
?? docs/audits/F4_0_RESULT_CONTRACT_REMEDIATION_REPORT.md
?? scripts/audits/
?? test_import.py
```

- **HEAD y rama:** sin cambios (`ae4e7319759a2d663150dd82d4f2f4fe007269fc`, `main`).
- **Staged:** vacío (`git diff --cached --name-only` sin salida).
- **Untracked:** 12 entradas preexistentes conservadas; único archivo nuevo producido en esta auditoría: el presente informe.
- **Comandos Git destructivos ejecutados:** **ninguno** (`reset`, `restore`, `checkout`, `clean`, `stash`, `commit`, `rebase`, `merge` no usados).
- **`None-shm` y `None-wal`:** solo listados por `git status`; no abiertos, copiados, movidos, eliminados ni modificados.

---

## 3. Inventario de informes inspeccionados (12 informes)

| Informe | Existe | Resumen de hallazgo clave |
|---|---|---|
| `ENGINE_STATIC_AUDIT.md` | Sí | Auditoría estática del motor original; detectó riesgos R1–R13 (pérdida de datos en `cmd_update`, `sys.exit()` en CLI, rutas hardcodeadas, Tesseract hardcodeado). |
| `ENGINE_INTEGRATION_GAPS.md` | Sí | Mapeo de 12 métodos contractuales `DocumentEngineAdapter`; brechas críticas en CLI, rutas, transaccionalidad, proveedores IA. |
| `ENGINE_REMEDIATION_PLAN.md` | Sí | Plan de estabilización E0–E5; 12 métodos contractuales definidos; `clean_derived_data` como método 11. |
| `F4_0_SCOPE_DIAGNOSTIC_REPORT.md` | Sí | Diagnóstico inicial F4-0; baseline `0b95593`; 12 PASS, 1 FAIL, 2 WARNING, 4 NOT_RUN, 1 INCONCLUSIVE. |
| `F4_0_CLEANUP_IMPLEMENTATION_REPORT.md` | Sí | Implementación inicial Bloque 2; 20 PASS, 4 NOT_RUN (C17–C20); `VALIDADO FUNCIONALMENTE`. |
| `F4_0_CLEANUP_RECOVERY_2C_REPORT.md` | Sí | Corrección del arnés Bloque 2C; 21 PASS, 5 FAIL, 1 NOT_RUN; confirmó defectos D1, D2, D3 productivos; **VALIDACIÓN FALLIDA**. |
| `F4_0_CLEANUP_REMEDIATION_REPORT.md` | Sí | Bloque 3: corrección D1, D2, D3; 31 PASS, 1 NOT_RUN; regresiones PASS; **REMEDIACIÓN SATISFACTORIA**. |
| `F4_0_FINAL_CLOSURE_AUDIT.md` | Sí | Auditoría Bloque 4; rechazó cierre por AUD-01 y AUD-02 críticos/altos; **CIERRE F4-0 RECHAZADO**. |
| `F4_0_BACKUP_RECOVERY_REMEDIATION_REPORT.md` | Sí | Bloque 5: corrigió AUD-01 y AUD-02; 37 PASS, 1 NOT_RUN (V05); **REMEDIACIÓN PARCIAL** (AUD-03 pendiente). |
| `F4_0_RESULT_CONTRACT_REMEDIATION_REPORT.md` | Sí | Bloque 6: normalizó contrato DTO; 47 PASS, 1 NOT_RUN; DTO-01…DTO-10 PASS; **REMEDIACIÓN SATISFACTORIA**. |
| `F4_0_DTO_DEFAULT_NORMALIZATION_REPORT.md` | Sí | Bloque 6B: default `restoration_possible=False`; DTO-11…DTO-16 PASS; 26 PASS / 47 PASS; **NORMALIZACIÓN SATISFACTORIA**. |
| `F4_0_CLEANUP_RECOVERY_2C_REPORT.md` | Sí (duplicado de entrada 6) | — |

**Todos los 11 informes únicos existen y fueron leídos.** No se inventaron resultados ni se reconstruyó evidencia inexistente.

---

## 4. Resumen consolidado de Bloques 1–6B

| Bloque | Foco | Archivos productivos | Archivos de prueba | Dictamen reportado |
|---|---|---|---|---|
| 1 | Conexiones CLI / `unit_of_work` | `cli.py`, `database.py` | `test_f4_0_cli_connections.py` | Validación funcional completa (REPORTADO) |
| 2 | Implementación inicial `clean_derived_data` | `document_engine_adapter.py` | `test_f4_0_cleanup.py` (nuevo) | VALIDADO FUNCIONALMENTE (REPORTADO) |
| 2B/2C | Corrección arnés de pruebas | — | `test_f4_0_cleanup_recovery.py` | Defectos D1, D2, D3 confirmados; VALIDACIÓN FALLIDA (REPORTADO) |
| 3 | Remediación D1 (atomicidad), D2 (restauración post-commit), D3 (cierres) | `document_engine_adapter.py` | `test_f4_0_cleanup_recovery.py` | REMEDIACIÓN SATISFACTORIA (REPORTADO) |
| 4 | Auditoría de cierre | — | — | CIERRE RECHAZADO: AUD-01 CRÍTICO, AUD-02 ALTO (REPORTADO) |
| 5 | Corrección AUD-01 (backup inexistente), AUD-02 (verificación interna) | `document_engine_adapter.py` | `test_f4_0_cleanup_recovery.py` (B04, V07–V11, RI01) | REMEDIACIÓN PARCIAL (AUD-03 pendiente) (REPORTADO) |
| 6 | Normalización contrato `CleanupReportDTO` (AUD-03) | `document_engine_adapter.py` (`build()`) | `test_f4_0_cleanup.py` (C04/C05), `test_f4_0_cleanup_recovery.py` (DTO-01…DTO-10) | REMEDIACIÓN SATISFACTORIA (REPORTADO) |
| 6B | Default `restoration_possible=False` en DTO (AUD-03 residual) | `models.py` (línea 207) | `test_f4_0_cleanup.py` (DTO-11…DTO-16) | NORMALIZACIÓN SATISFACTORIA (REPORTADO) |

**Acumulación de cambios productivos autorizados:**

| Archivo | Bloques que lo modificaron | Estado actual (REVISADO ESTÁTICAMENTE) |
|---|---|---|
| `document_engine_adapter.py` | 2, 3, 5, 6 | `clean_derived_data()` completa con estados de backup, `has_valid_backup()`, `recover()`, `_verify_restored_database()`, `_snapshot_from_connection()`, `build()` coherente |
| `models.py` | 6B | `CleanupReportDTO.restoration_possible: bool = False` (línea 207) |
| `test_f4_0_cleanup.py` | 2, 6, 6B | C01–C16, C21–C24 PASS; C17–C20 NOT_RUN; DTO-11…DTO-16 añadidos y críticos |
| `test_f4_0_cleanup_recovery.py` | 2C, 3, 5, 6 | B01–B05, R01–R03, V01–V04, V06–V11, W01–W05, A01–A04, C01–C06, D1P, D1F, D2R, RI01, DTO-01…DTO-10 PASS; V05 NOT_RUN |

---

## 5. Evaluación individual de AUD-01 a AUD-05

### AUD-01 — Restauración desde backup inexistente o no verificado

**Clasificación: CORREGIDO** (REPORTADO + REVISADO ESTÁTICAMENTE)

**Evidencia consolidada:**

| Criterio | Estado | Evidencia (REVISADO ESTÁTICAMENTE en `document_engine_adapter.py`) |
|---|---|---|
| La recuperación exige un backup válido | ✅ | `recover()` (línea 2684) comienza con `if not has_valid_backup():` → retorna error sin abrir ruta ausente. |
| La validación ocurre antes de abrir para restauración | ✅ | `has_valid_backup()` (línea 2641) exige `backup_verified=True`, `backup_state != "deleted"`, archivo existe y `st_size > 0`. |
| No se crea BD vacía mediante `sqlite3.connect()` ante ausencia del backup | ✅ | Si `has_valid_backup()` es False, `recover()` **no ejecuta** `sqlite3.connect(str(backup_path))`. |
| Backup sospechoso no puede usarse como fuente | ✅ | Estado `suspect` (línea 2792) se asigna cuando falla la verificación previa; `has_valid_backup()` exige `backup_verified=True`. |
| Fallo previo a la limpieza no inicia recuperación innecesaria | ✅ | Fases 1–3 (líneas 2747–2797) retornan directamente con `build(False, ...)` sin llamar a `recover()`. |

**Pruebas específicas del Bloque 5 (REPORTADO):**
- B04: fallo solo en creación → `RW=1, RO=0`, snapshot idéntico, sin restauración.
- V11: backup no verificado conservado → DTO con `backup_available=False`, `restoration_possible=False`.
- RI01: helper compartido `_verify_backup_before_destructive()` invocado desde `reindex_collection()` y `clean_derived_data()` — PASS.

---

### AUD-02 — Verificación interna de la restauración

**Clasificación: CORREGIDO** (REPORTADO + REVISADO ESTÁTICAMENTE)

**Evidencia consolidada:**

| Criterio | Estado | Evidencia (REVISADO ESTÁTICAMENTE) |
|---|---|---|
| Restauración mediante SQLite Backup API | ✅ | `recover()` líneas 2702–2710: `src = sqlite3.connect(str(backup_path))`; `dst = sqlite3.connect(str(db_path))`; `src.backup(dst)`. |
| Comprueba `integrity_check` | ✅ | `_verify_restored_database()` línea 2612: `PRAGMA integrity_check == 'ok'` o lanza `RuntimeError`. |
| Comprueba `foreign_key_check` | ✅ | `_verify_restored_database()` línea 2614: `PRAGMA foreign_key_check` vacío o lanza `RuntimeError`. |
| Compara snapshot restaurado con esperado | ✅ | `_verify_restored_database()` línea 2616: `_snapshot_from_connection(conn) == expected_snapshot`. |
| Conserva backup si restauración no verificable | ✅ | `recover()` líneas 2717–2737: si `verification_error` o `reopen_error`, mensaje `restauración no verificada`, backup conservado, estado no pasa a `deleted`. |
| No elimina backup antes de completar verificación | ✅ | `remove_backup_files(True)` solo se llama en línea 2739 **después** de `restore_verified = True` y verificación exitosa. |

**Alineación con escenarios V07, V08, V09 del Bloque 5 (REPORTADO):**
- V07: verificación interna registrada — `integrity=ok`, `fk=0`, hashes original/restaurado iguales.
- V08: alteración post-copia detectada — verificación falla, `success=False`, mensaje `restauración no verificada`, backup conservado.
- V09: excepción inyectada en verificación — backup conservado, 10 conexiones auxiliares cerradas.

---

### AUD-03 — Coherencia del contrato `CleanupReportDTO`

**Clasificación: CORREGIDO** (REPORTADO + REVISADO ESTÁTICAMENTE)

**Semántica actual (REVISADO ESTÁTICAMENTE en `models.py` y `document_engine_adapter.py`):**

| Campo | Significado implementado | Evidencia |
|---|---|---|
| `backup_available` | `has_valid_backup()`: verificado, no eliminado, archivo existente, tamaño > 0. **Estado final.** | `build()` línea 2670: `available = has_valid_backup()`; `backup_available=available`. |
| `restoration_possible` | **Idéntico a `backup_available`**; no se calculan caminos separados. | `build()` línea 2674: `restoration_possible=available`. |
| `items_removed` | Eliminaciones confirmadas y persistentes. `recover()` lo reinicia a 0 (línea 2686). | `items_removed` acumulado en limpieza; `recover()` pone 0 antes de restaurar. |
| `errors` | Errores de creación, verificación, limpieza, post-commit, restauración, verificación, `unlink`; sin duplicar el error original. | Lista `errors` acumulada en todo el flujo; `build()` pasa `list(errors)`. |

**Construcción y serialización (REVISADO ESTÁTICAMENTE en `models.py:202-215`):**

```python
@dataclass
class CleanupReportDTO:
    items_removed: int = 0
    backup_available: bool = False
    restoration_possible: bool = False  # ← Bloque 6B: era True
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CleanupReportDTO':
        return cls(**data)
```

**Productor real (`clean_derived_data`) mantiene coherencia (DTO-16, REPORTADO):**
- Éxito: `backup_available=False`, `restoration_possible=False`, `items_removed=11`.
- Error pre-verificación: `False/False`, items 0.
- Error con backup conservado: `True/True`, items 0.
- Ninguna ruta del productor genera combinación contradictoria.

**Limitación conocida (documentada, no corregida en este alcance):**
El DTO **admite construcción explícita contradictoria**:
```python
CleanupReportDTO(backup_available=False, restoration_possible=True)  # permitido por el tipo
```
- No hay consumidores productivos que lo hagan (DTO-10: GUI no referencia DTO; DTO-13: solo combinaciones coherentes probadas).
- No se añadió `__post_init__`, validación ni cambio de contrato público (fuera de alcance autorizado).
- **Esto es una limitación del constructor público, no un fallo del productor actual.**

---

### AUD-04 — Distinción entre fallos de creación y apertura del backup

**Clasificación: CORREGIDO** (REPORTADO + REVISADO ESTÁTICAMENTE)

**Evidencia consolidada:**

| Escenario | Diferenciado | Evidencia |
|---|---|---|
| Fallo de creación del backup | ✅ | Fase 2 (líneas 2752–2768): `except` captura error de `src.backup(dst)` → retorno inmediato sin limpieza ni restauración. |
| Fallo de primera apertura (verificación) | ✅ | Fase 3 (líneas 2782–2797): conexión RO para `integrity_check` y snapshot; fallo → estado `suspect`, aborto, backup conservado. |
| Fallo de apertura durante restauración | ✅ | `recover()` líneas 2702–2710: `src.backup(dst)` en bloque `try`; fallo → `restore_error`, backup conservado. |
| Aperturas posteriores para verificar estado | ✅ | Fase 5 (líneas 2846–2855): verificación RO post-commit; fallo → entra a `recover()` porque limpieza ya commiteada. |

**Prueba B04 (REPORTADO):** inyecta fallo **solo en la primera apertura RW** de creación (`len(rw_seen) == 1`); permite aperturas RO posteriores. Resultado: `RW=1, RO=0`, `residuales=[]`, `success=False`, snapshot idéntico. Demuestra que no se abrió BD vacía ni se restauró.

---

### AUD-05 — Residuos de backup de `reindex_collection()`

**Clasificación: DEUDA TÉCNICA INDEPENDIENTE / PENDIENTE** (REPORTADO + REVISADO ESTÁTICAMENTE)

**Evidencia (REVISADO ESTÁTICAMENTE en `document_engine_adapter.py:2883-2954`):**

- `reindex_collection()` crea backup `*.bak_reindex_*` (línea 2901).
- Usa SQLite Backup API y verifica `integrity_check` (líneas 2905–2911).
- En éxito: `backup_path.unlink()` con `try/except: pass` (líneas 2925–2928) — **ignora fallos de eliminación**.
- En fallo: rollback restaura BD (líneas 2940–2946) y luego `backup_path.unlink()` con `try/except: pass` (líneas 2950–2953) — **ignora fallos**.
- No elimina `-wal`/`-shm` auxiliares.
- RI01 (REPORTADO) invocó el helper compartido desde `reindex_collection()`: `success=True`, backup limpio en test, pero **comportamiento residual documentado**.

**Impacto en `clean_derived_data()`: NINGUNO DIRECTO.**
- `clean_derived_data()` usa su propio backup `*.bak_cleanup_*` y su propia máquina de estados.
- `_verify_backup_before_destructive()` es helper compartido (crea/verifica copia temporal auxiliar y la elimina), **no** el backup principal de limpieza ni de reindexación.
- AUD-05 es un riesgo **independiente** de acumulación de archivos en Windows, asignable a fase posterior de mantenimiento (`reindex_collection`).

**No se utiliza AUD-05 para ocultar problemas de F4-0.** F4-0 se evalúa por sus propios criterios.

---

## 6. Consolidación de pruebas y resultados

### 6.1 Resultados reportados por Bloque 6B (última ejecución documentada)

| Suite | PASS | FAIL | WARNING | ERROR | NOT_RUN | BLOCKED | INCONCLUSIVE | Exit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `test_f4_0_cleanup.py` | 26 | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| `test_f4_0_cleanup_recovery.py` | 47 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| `test_f4_0_cli_connections.py` | (críticas PASS) | 0 | 0 | 0 | (algunas) | 0 | 0 | 0 |
| `py_compile` (models, adapter, tests) | — | — | — | — | — | — | — | 0 |

**Desglose crítico `test_f4_0_cleanup.py` (REPORTADO):**
- C01–C16, C21–C24: PASS (20 pruebas funcionales + 4 DTO nuevas + 2 regresión).
- DTO-11…DTO-16: PASS (6 pruebas de contrato DTO).
- C17–C20: NOT_RUN (4 pruebas de inyección de fallos).

**Desglose crítico `test_f4_0_cleanup_recovery.py` (REPORTADO):**
- Backup: B01–B05 PASS (5).
- Atomicidad: R01–R03, D1P, D1F PASS (5).
- Restauración: V01–V04, V06–V11 PASS (10).
- Pendiente histórico: V05 NOT_RUN (1).
- Temporales: W01–W05 PASS (5).
- Constructor: A01–A04 PASS (4).
- Conexiones: C01–C06 PASS (6).
- Restauración fallida: D2R PASS (1).
- Helper compartido: RI01 PASS (1).
- DTO-01…DTO-10: PASS (10).
- **Total: 47 PASS, 1 NOT_RUN.**

**Regresiones (REPORTADO):**
- Bloque 1 (CLI): PASS.
- Bloque 2 (`test_f4_0_cleanup.py`): PASS.
- Compilaciones: `models.py`, `adapter.py`, `database.py`, tests — todas PASS.

### 6.2 Pruebas NOT_RUN y justificación de impacto

| Prueba | Qué verifica | Cubierta por otras pruebas | Riesgo residual | Bloqueante para cierre |
|---|---|---|---|---|
| **V05** | Mecanismo alternativo de restauración ausente | V03, V04 ejecutan restauración real post-commit con snapshot, integridad, FK | **Ninguno** — la restauración existe y fue verificada funcionalmente; V05 solo documentaría ausencia de alternativa, que no existe porque la principal funciona. | **No** |
| **C17** | Fallo antes de limpieza (inyección en backup) | B04, B05 cubren fallos de creación/verificación con snapshot idéntico | Bajo — comportamiento equivalente probado en arnés de recuperación. | **No** |
| **C18** | Fallo durante limpieza (inyección en `unit_of_work`) | R01, R02, D1P, D1F usan triggers SQLite reales que abortan dentro de la transacción; V06 inyecta fallo post-commit. | Bajo — rollback transaccional y restauración post-commit probados con contenido real. | **No** |
| **C19** | Fallo durante validación posterior | V06 inyecta fallo en verificación post-commit; V08/V09 inyectan fallos en verificación de restauración. | Bajo — ruta de recuperación verificada. | **No** |
| **C20** | Verificar restauración mediante backup | V01, V03, V04, V06, V07, V08, V09, V10, V11 cubren restauración completa con snapshots, integridad, FK. | **Ninguno** — restauración verificada exhaustivamente en arnés de recuperación. | **No** |

**Conclusión:** Las 5 pruebas NOT_RUN (V05, C17–C20) **no bloquean el cierre funcional de F4-0**. Cada comportamiento que pretendían verificar está cubierto por evidencia funcional real en el arnés de recuperación (Bloque 5/6), con snapshots completos por contenido, conexiones independientes y inyecciones reales. No se convierte ningún NOT_RUN en PASS por inferencia; se documentan explícitamente como pendientes históricos con justificación técnica.

---

## 7. Verificación de trazabilidad Git

### 7.1 Atribución de cambios por bloque (REVISADO ESTÁTICAMENTE vía `git diff`)

| Archivo | Bloque 2 (inicial) | Bloque 3 (D1/D2/D3) | Bloque 5 (AUD-01/02) | Bloque 6 (DTO contrato) | Bloque 6B (DTO default) |
|---|---|---|---|---|---|
| `document_engine_adapter.py` | `clean_derived_data()` esqueleto + `_verify_backup_before_destructive()` con `shutil.copy2` | `raise` en `except` limpieza; restauración post-commit con `src.backup(dst)`; cierres `finally`; `remove_backup_files()`; SQLite Backup API en verificación previa | Estados de backup (`absent`→`created`→`verified`→`suspect`→`restore_copied`→`restore_verified`→`deleted`); `has_valid_backup()`; `recover()` con guarda previa; `_verify_restored_database()`; `_snapshot_from_connection()`; `_after_restore_copy()` | `build()` usa `has_valid_backup()` para ambos indicadores; elimina warning legado | Sin cambios |
| `models.py` | Sin cambios | Sin cambios | Sin cambios | Sin cambios | `restoration_possible: bool = False` (línea 207) |
| `test_f4_0_cleanup.py` | C01–C24 (20 PASS, 4 NOT_RUN) | Regresión Bloque 1 integrada | C04/C05 semántica legacy (esperaban `backup_available=True`) | C04/C05 reescritas a semántica final; observador RW/RO; DTO-11…DTO-16 añadidos | DTO-11…DTO-16 registrados como críticos |
| `test_f4_0_cleanup_recovery.py` | B01–B05, R01–R03, V01–V04, V06, W01–W05, A01–A04, C01–C06 (21 PASS, 5 FAIL) | D1-T02, D2-T03, D3-T02/T03 añadidos; W01/W02/V06 actualizados | B04 reescrito; V07–V11, RI01 añadidos; inyecciones y constantes | DTO-01…DTO-10 añadidos y críticos | Sin cambios |

**Cambios preexistentes al Bloque 3 (ya en working tree antes de Bloque 3):**
- `test_f4_0_cleanup_recovery.py` y `document_engine_adapter.py` ya aparecían modificados en `git status` al iniciar Bloque 3 (confirmado en informe Bloque 3, sección 2). El `raise` de D1 se añadió en etapa previa al Bloque 3.

**No se atribuye a un bloque cambios que ya existían antes.** La atribución anterior respeta la cronología reportada en cada informe.

### 7.2 Integridad del estado Git (CONFIRMADO)

- **HEAD:** `ae4e7319759a2d663150dd82d4f2f4fe007269fc` (sin cambios desde el inicio de F4-0).
- **Rama:** `main` (sin `switch`, `checkout`, `reset`).
- **Staged:** vacío.
- **Untracked:** 12 entradas preexistentes intactas; único archivo nuevo: este informe.
- **Comandos destructivos:** **ninguno ejecutado** durante esta auditoría.
- **`None-shm` y `None-wal`:** solo listados; no tocados.

---

## 8. Revisión de alcance y archivos prohibidos

### 8.1 Archivos productivos modificados en F4-0 (autorizados)

| Archivo | Autorizado en | Estado |
|---|---|---|
| `vendor/document_engine/src/documental/document_engine_adapter.py` | Bloques 2, 3, 5, 6 | ✅ Dentro de alcance |
| `vendor/document_engine/src/documental/models.py` | Bloque 6B | ✅ Dentro de alcance |

### 8.2 Archivos prohibidos — verificación de ausencia de cambios (REVISADO ESTÁTICAMENTE)

| Archivo prohibido | `git diff --name-only` lo incluye? | Estado |
|---|---|---|
| `src/tech_cyan/ui/main_window.py` | **No** | ✅ Sin cambios F4-0 |
| `vendor/document_engine/src/documental/database.py` | **No** | ✅ Sin cambios F4-0 (solo compilado como regresión) |
| `vendor/document_engine/src/documental/cli.py` | **No** | ✅ Sin cambios F4-0 (cambios son del Bloque 1, previo a F4-0) |
| `vendor/document_engine/src/documental/operations/update.py` | **No** | ✅ Sin cambios F4-0 |
| `pyproject.toml` | **No** | ✅ Sin cambios |
| Configuración / dependencias / esquema SQLite | **No** | ✅ Sin cambios |

**Hallazgo:** `cli.py` y `operations/update.py` muestran cambios en la historia Git (Bloque 1, previo a F4-0), pero **no tienen modificaciones en el working tree actual atribuibles a F4-0**. El `git diff` actual solo lista los 4 archivos autorizados.

---

## 9. Estado de la GUI (REVISADO ESTÁTICAMENTE en `src/tech_cyan/ui/main_window.py`)

| Criterio | Estado | Evidencia |
|---|---|---|
| `main_window.py` sin cambios F4-0 | ✅ | No aparece en `git diff`; `git log --oneline -n 1 -- src/tech_cyan/ui/main_window.py` anterior a F4-0. |
| `btn_clean` permanece deshabilitado | ✅ | Línea 166-172: `state="disabled"`; comentario línea 287: `"btn_clean ya está deshabilitado permanentemente (no implementado)"`. |
| Mapeo Adapter → GUI | ✅ | `_run_maintenance()` (línea 263) incluye `"clean_derived_data": self.adapter.clean_derived_data` en `op_map` (línea 271). |
| Presentación de resultados coherente | ✅ | `_display_maintenance_result()` (línea 421) tiene rama `elif operation == "clean_derived_data":` (línea 453) que muestra `items_removed`, `backup_available`, `restoration_possible`, `errors` desde `result.data`. |
| Cambios de interfaz no autorizados | ✅ **Ninguno** | No hay habilitación de botón, ni nuevos widgets, ni cambios de layout. |

**Conclusión:** La estabilización del motor **no equivale a integración funcional completa en la interfaz**. El botón sigue deshabilitado; el mapeo y la presentación existen pero no se han validado en ejecución real de GUI. F4-1 (integración GUI) queda pendiente.

---

## 10. Deudas técnicas y limitaciones consolidadas

| Elemento | Estado | Origen | Impacto en F4-0 |
|---|---|---|---|
| **AUD-01** | CORREGIDO | Bloque 5 | Resuelto; validado con B04, V11, RI01. |
| **AUD-02** | CORREGIDO | Bloque 5 | Resuelto; validado con V07, V08, V09. |
| **AUD-03** | CORREGIDO | Bloque 6 + 6B | Contrato coherente en productor; default `False/False`; limitación conocida en constructor público documentada. |
| **AUD-04** | CORREGIDO | Bloque 5 | Diferenciado en B04; fallos de creación vs verificación vs restauración vs post-commit. |
| **AUD-05** | DEUDA INDEPENDIENTE | Preexistente / `reindex_collection()` | No afecta a `clean_derived_data()`; asignar a fase posterior de mantenimiento. |
| **V05** | NOT_RUN | Bloque 2C/3/5/6 | No bloqueante; restauración principal verificada en V03/V04. |
| **C17–C20** | NOT_RUN | Bloque 2 | No bloqueantes; cubiertos por R01/R02, D1P/D1F, V06, V01/V03/V04 en arnés de recuperación. |
| **Construcciones DTO contradictorias** | LIMITACIÓN CONOCIDA | Bloque 6/6B | `CleanupReportDTO(backup_available=False, restoration_possible=True)` permitido por tipo; sin consumidores productivos; no corregido por alcance. |
| **Cambios sin commit** | ESTADO DE TRAZABILIDAD | Todos los bloques | Working tree con 4 archivos modificados; HEAD sin commits; punto de recuperación solo en `ae4e7319`. |
| **Integración `btn_clean`** | PENDIENTE | F4-1 | Botón deshabilitado; mapeo y presentación existen; no validado en GUI real. |
| **F4-1** | NO INICIADA | — | Integración GUI y habilitación de limpieza. |
| **F-04** | NO INICIADA | — | Fase posterior de mantenimiento/operaciones. |
| **Residuales `reindex_collection()`** | DEUDA | Bloque 5 (RI01) | `*.bak_reindex_*`, `-wal`, `-shm` pueden acumularse en Windows; comportamiento previo no modificado. |

---

## 11. Verificación de criterios para dictamen final (sección 11 del mandato)

| Criterio (CIERRE APROBADO) | Cumplido | Evidencia |
|---|---|---|
| AUD-01 a AUD-04 corregidos y respaldados por evidencia suficiente | ✅ | Secciones 5.1–5.4: REPORTADO (ejecuciones Bloques 5/6) + REVISADO ESTÁTICAMENTE (código actual). |
| Contrato de resultados coherente en productor real | ✅ | Sección 5.3: `build()` deriva ambos de `has_valid_backup()`; DTO-16 PASS (REPORTADO). |
| No fallos críticos/altos abiertos dentro de alcance F4-0 | ✅ | AUD-01/02 eran CRÍTICO/ALTO en Bloque 4; resueltos en Bloque 5. AUD-03 resuelto en Bloques 6/6B. AUD-04 resuelto en Bloque 5. |
| Cambios identificados y trazados | ✅ | Sección 7.1: atribución por bloque verificada contra `git diff`. |
| Pruebas pendientes documentadas y justificadas como no bloqueantes | ✅ | Sección 6.2: V05, C17–C20 con justificación técnica individual. |
| AUD-05 identificado como deuda separada | ✅ | Sección 5.5: no afecta a `clean_derived_data()`, asignado a fase posterior. |
| No modificaciones no autorizadas que comprometan el cierre | ✅ | Sección 8.2: 5 archivos prohibidos sin cambios en working tree actual. |

**Todos los criterios de CIERRE F4-0 APROBADO se cumplen.**

---

## 12. Dictamen final

### ✅ CIERRE F4-0 APROBADO

**Justificación:**

1. **AUD-01 y AUD-02 (críticos/altos del Bloque 4) están corregidos** y verificados funcionalmente en el Bloque 5 con 37 pruebas PASS, incluyendo escenarios de fallo de creación (B04), verificación interna completa (V07/V08/V09), protección del backup (V10/V11) y helper compartido (RI01). La implementación actual en `document_engine_adapter.py` (REVISADO ESTÁTICAMENTE) exige backup válido antes de restaurar, usa SQLite Backup API, verifica `integrity_check` + `foreign_key_check` + snapshot, y solo elimina el backup tras verificación exitosa.

2. **AUD-03 (contrato DTO) está corregido** en dos pasos: Bloque 6 normalizó el productor (`build()` deriva ambos indicadores de `has_valid_backup()`), Bloque 6B corrigió el valor predeterminado (`restoration_possible=False`). El productor real mantiene `restoration_possible == backup_available` en todas las rutas (DTO-16 PASS). La limitación residual (constructor público admite combinaciones contradictorias) está documentada, no tiene consumidores productivos y estaba fuera de alcance autorizado.

3. **AUD-04 está corregido**: B04 demuestra distinción real entre fallo de creación (solo RW=1) y aperturas posteriores; el código diferencia fases de creación, verificación previa, limpieza, verificación post-commit y restauración, cada una con manejo de errores propio.

4. **AUD-05 es deuda independiente** de `reindex_collection()`, no afecta a `clean_derived_data()`, y queda asignada a fase posterior.

5. **Trazabilidad Git completa**: 4 archivos modificados autorizados, HEAD inalterado, sin commits, sin operaciones destructivas, untracked preservados incluyendo `None-shm`/`None-wal`.

6. **Pruebas pendientes (V05, C17–C20) no bloquean**: cada comportamiento está cubierto por evidencia funcional real en el arnés de recuperación con snapshots por contenido, conexiones independientes e inyecciones reales. Se documentan explícitamente como NOT_RUN con justificación técnica; no se convierten en PASS por inferencia.

7. **GUI sin cambios F4-0**: `btn_clean` deshabilitado, mapeo y presentación existen pero no validados en ejecución real; F4-1 queda como fase explícita de integración.

---

## 13. Recomendación del siguiente paso

| Paso | Descripción | Condición |
|---|---|---|
| **1. Commit de consolidación F4-0** | Crear commit único con los 4 archivos modificados y los 3 informes nuevos (Bloques 5, 6, 6B, 7) | Requiere autorización expresa del usuario. |
| **2. Iniciar F4-1 (Integración GUI)** | Habilitar `btn_clean`, validar presentación de resultados en `main_window.py`, probar flujo completo usuario → Adapter → GUI | Requiere autorización expresa; depende de commit F4-0. |
| **3. Resolver AUD-05 (deuda `reindex_collection`)** | Modificar `reindex_collection()` para eliminar `-wal`/`-shm` y manejar errores de `unlink` sin `except: pass`; añadir pruebas de residuales | Fase posterior de mantenimiento; no bloquea F4-1. |
| **4. Evaluar V05 y C17–C20** | Decidir si ejecutar inyecciones de fallos en `test_f4_0_cleanup.py` para cobertura histórica completa | Opcional; no bloqueante para cierre ni para F4-1. |
| **5. Validación en colección real (opcional)** | Ejecutar `clean_derived_data()` sobre colección de prueba controlada (no producción) | Solo tras F4-1 y con backups verificados. |

**No se debe iniciar F4-1 ni F-04 sin commit de consolidación F4-0 y autorización expresa.**

---

## 14. Confirmaciones de cierre de auditoría (condiciones de finalización §14)

1. ✅ **Informe único creado:** `docs/audits/F4_0_FINAL_CLOSURE_AND_TRACEABILITY_REPORT.md`
2. ✅ **Dictamen mostrado:** **CIERRE F4-0 APROBADO**
3. ✅ **Hallazgos corregidos:** AUD-01, AUD-02, AUD-03, AUD-04 | **Pendientes:** AUD-05 (deuda), V05, C17–C20 (NOT_RUN justificados), limitación DTO constructor público.
4. ✅ **Archivos inspeccionados:** 4 productivos, 3 de pruebas, 11 informes, estado Git, GUI.
5. ✅ **Estado Git final mostrado:** sección 2 y 7.2 (HEAD `ae4e7319`, 4 modificados, 12 untracked, sin staged).
6. ✅ **Código productivo no modificado durante esta auditoría:** confirmado (solo lectura).
7. ✅ **Pruebas existentes no modificadas:** confirmado (solo lectura de informes y código).
8. ✅ **GUI no modificada:** confirmado (solo lectura estática de `main_window.py`).
9. ✅ **Operaciones destructivas no ejecutadas:** confirmado (ningún `git reset/restore/clean/checkout/stash/commit/rebase/merge`).
10. ✅ **`None-shm` y `None-wal` intactos:** confirmado (solo listados en `git status`).
11. ✅ **Ningún commit creado:** confirmado (HEAD inalterado).

---

## 15. DETENCIÓN OBLIGATORIA

**Esta auditoría finaliza aquí.**  
Se entrega el informe y se espera **autorización expresa del usuario** para cualquier paso siguiente.

No se ejecutará: F4-1, F-04, habilitación de `btn_clean`, rediseño de GUI, correcciones adicionales, limpieza de backups de reindexación, cambios de concurrencia, creación de commits.

---

*Fin del informe — F4-0 Bloque 7 — 2026-11-30*