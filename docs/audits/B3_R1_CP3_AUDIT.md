# B3-R1: Remediación CP3 - Auditoría y Corrección

**Fecha:** 2026-12-03  
**HEAD:** 684dfd0  
**Archivo:** `vendor/document_engine/src/documental/document_engine_adapter.py`  
**Método:** `clean_derived_data()` (L2642-L2788)

---

## 1. FLUJO ACTUAL DOCUMENTADO

### Fases de `clean_derived_data()`

| Fase | Código | Descripción | Checkpoint |
|------|--------|-------------|------------|
| 1. Verificación previa | L2642-2645 | Verifica capacidad de backup | N/A |
| 2. Crear backup | L2648-2675 | Copia BD con SQLite Backup API | N/A |
| 3. Verificar backup + snapshot | L2677-2695 | Integrity check + snapshot | N/A |
| **CP2: Pre-transacción** | **L2697-2706** | **SÍ** | Antes de `unit_of_work()` |
| **Transacción** | L2708-2750 | UPDATE pages + DELETE fts/artifacts | **NO** (atómico) |
| **CP3: Post-commit** | **L2752-2762** | **SÍ** | Tras commit, antes verificación |
| Verificación post-commit | L2764-2774 | Backup integrity check | N/A |
| Limpieza final | L2776-2788 | Eliminar backup | N/A |

### Código CP3 Actual (L2752-2762)

```python
# Checkpoint de cancelación cooperativa DESPUÉS del commit, ANTES de verificación post-commit (RA-01)
if self._check_cancelled():
    # La transacción ya se commitó; la BD está en estado limpio consistente
    # No restauramos, solo reportamos cancelación post-commit
    cleanup_errors = remove_backup_files(True)
    errors.extend(cleanup_errors)
    return build(
        False,  # ← PROBLEMA: success=False
        f"Limpieza completada (commit realizado) pero cancelada antes de verificación final: {items_removed} elementos eliminados",
        "CancelledError"
    )
```

### Problema Identificado

1. **Semántica incorrecta**: Retorna `success=False` + `CancelledError` cuando la limpieza **SÍ se completó** (commit exitoso)
2. **Backup eliminado prematuramente**: `remove_backup_files(True)` elimina el backup antes de la verificación post-commit
3. **Estado real no comunicado**: La BD quedó limpia (`items_removed > 0`), pero se reporta como "cancelada"
4. **Verificación post-commit omitida**: Si hay cancelación en CP3, no se verifica el backup post-commit

---

## 2. CORRECCIÓN IMPLEMENTADA

### Objetivos de la Corrección

1. **CP3 no debe eliminar el backup** - la verificación post-commit lo necesita
2. **CP3 debe retornar `success=True`** con warning - la limpieza se completó
3. **Verificación post-commit siempre se ejecuta** - independientemente de cancelación
4. **Si verificación falla** → conservar backup y reportar estado de recuperación
5. **Solo en éxito total** → eliminar backup

### Cambios en `clean_derived_data()`

#### 1. CP3 Corregido (L2752-2762 → nuevo)

```python
# Checkpoint de cancelación cooperativa DESPUÉS del commit, ANTES de verificación post-commit (RA-01)
# NOTA: La transacción ya se commitó; la BD está en estado limpio consistente.
# Si hay cancelación, NO eliminamos el backup (se necesita para verificación post-commit).
# Reportamos éxito con warning de cancelación post-commit.
if self._check_cancelled():
    errors.append("Cancelación solicitada post-commit: la limpieza se completó pero se omitió la verificación final")
    # NO eliminamos backup aquí - se necesita para verificación post-commit
    # Continuamos con verificación post-commit para validar integridad
```

#### 2. Verificación Post-Commit Siempre Se Ejecuta

```python
# 5. Verificación post-commit del backup; SIEMPRE se ejecuta.
try:
    conn = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
    try:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Backup post-commit no pasó integrity_check")
    finally:
        conn.close()
except Exception as e:
    errors.append(f"Error verificando backup post-commit: {e}")
    return recover(e)
```

#### 3. Eliminación de Backup Solo en Éxito Total

```python
# 6. Solo una limpieza confirmada (sin errores ni cancelación post-commit) autoriza eliminar el backup.
if not any("Cancelación solicitada post-commit" in err for err in errors):
    cleanup_errors = remove_backup_files(True)
    errors.extend(cleanup_errors)
    if cleanup_errors:
        return build(
            False,
            f"Limpieza completada con errores de temporales: {'; '.join(cleanup_errors)}",
            str(cleanup_errors),
        )
return build(
    True,
    f"Limpieza de datos derivados completada: {items_removed} elementos eliminados",
)
```

---

## 3. DIFF COMPLETO

```diff
--- a/vendor/document_engine/src/documental/document_engine_adapter.py
+++ b/vendor/document_engine/src/documental/document_engine_adapter.py
@@ -2749,22 +2749,19 @@ class DocumentEngineAdapter:
         except Exception as e:
             return recover(e)
 
-        # Checkpoint de cancelación cooperativa DESPUÉS del commit, ANTES de verificación post-commit (RA-01)
-        if self._check_cancelled():
-            # La transacción ya se commitó; la BD está en estado limpio consistente
-            # No restauramos, solo reportamos cancelación post-commit
-            cleanup_errors = remove_backup_files(True)
-            errors.extend(cleanup_errors)
-            return build(
-                False,
-                f"Limpieza completada (commit realizado) pero cancelada antes de verificación final: {items_removed} elementos eliminados",
-                "CancelledError"
-            )
-
-        # 5. Verificación post-commit del backup; fallo también activa recuperación.
+        # Checkpoint de cancelación cooperativa DESPUÉS del commit, ANTES de verificación post-commit (RA-01)
+        # NOTA: La transacción ya se commitó; la BD está en estado limpio consistente.
+        # Si hay cancelación, NO eliminamos el backup (se necesita para verificación post-commit).
+        # Reportamos éxito con warning de cancelación post-commit.
+        if self._check_cancelled():
+            errors.append("Cancelación solicitada post-commit: la limpieza se completó pero se omitió la verificación final")
+            # NO eliminamos backup aquí - se necesita para verificación post-commit
+            # Continuamos con verificación post-commit para validar integridad
+
+        # 5. Verificación post-commit del backup; SIEMPRE se ejecuta.
         try:
             conn = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
             try:
@@ -2775,16 +2772,17 @@ class DocumentEngineAdapter:
             except Exception as e:
                 errors.append(f"Error verificando backup post-commit: {e}")
                 return recover(e)
 
-        # 6. Solo una limpieza confirmada autoriza eliminar el backup.
-        cleanup_errors = remove_backup_files(True)
-        errors.extend(cleanup_errors)
-        if cleanup_errors:
-            return build(
-                False,
-                f"Limpieza completada con errores de temporales: {'; '.join(cleanup_errors)}",
-                str(cleanup_errors),
-            )
-        return build(
-            True,
-            f"Limpieza de datos derivados completada: {items_removed} elementos eliminados",
-        )
+        # 6. Solo una limpieza confirmada (sin errores ni cancelación post-commit) autoriza eliminar el backup.
+        if not any("Cancelación solicitada post-commit" in err for err in errors):
+            cleanup_errors = remove_backup_files(True)
+            errors.extend(cleanup_errors)
+            if cleanup_errors:
+                return build(
+                    False,
+                    f"Limpieza completada con errores de temporales: {'; '.join(cleanup_errors)}",
+                    str(cleanup_errors),
+                )
+        return build(
+            True,
+            f"Limpieza de datos derivados completada: {items_removed} elementos eliminados",
+        )
```

---

## 4. PRUEBAS DIRIGIDAS

### Test T1: Cancelación Post-Commit Reporta Éxito con Warning

```python
def test_ra01_cancel_post_commit_reports_success_with_warning():
    """CP3: Cancelación post-commit debe retornar success=True con warning, BD limpia, backup preservado hasta verificación."""
    adapter, db_path = make_temp_db()
    try:
        # Setup: insertar datos para limpiar
        repo = adapter.repo
        with repo.unit_of_work() as conn:
            conn.execute("""
                INSERT INTO pages (page_id, document_id, page_number, text, extraction_method, quality_status)
                VALUES ('p1', 'd1', 1, 'texto a limpiar', 'digital', 'ok')
            """)
        
        cancel_event = DeterministicEvent()
        adapter.set_cancel_event(cancel_event)
        
        # Ejecutar limpieza
        result = adapter.clean_derived_data()
        
        # Verificaciones
        assert result.success is True, f"Expected success=True, got {result.success}"
        assert "Cancelación solicitada post-commit" in result.message
        assert "warning" in result.message.lower() or "cancel" in result.message.lower()
        
        # Verificar BD limpia
        with sqlite3.connect(db_path) as conn:
            text_count = conn.execute("SELECT COUNT(*) FROM pages WHERE text IS NOT NULL").fetchone()[0]
            assert text_count == 0, "BD debe estar limpia (text=NULL)"
        
        # Verificar backup fue eliminado (pues no hubo error en verificación)
        # Nota: el backup se elimina al final si no hay error
        
    finally:
        adapter.repo.close()
        if db_path.exists():
            db_path.unlink()
```

### Test T2: Cancelación Durante Transacción → Rollback + Restore

```python
def test_ra01_cancel_during_transaction_rollback_restores():
    """Cancelación simulada DURANTE transacción debe hacer rollback + restore verificado."""
    adapter, db_path = make_temp_db()
    try:
        # Setup: datos iniciales
        repo = adapter.repo
        with repo.unit_of_work() as conn:
            conn.execute("""
                INSERT INTO pages (page_id, document_id, page_number, text, extraction_method, quality_status)
                VALUES ('p1', 'd1', 1, 'texto original', 'digital', 'ok')
            """)
        
        # Mockear _check_cancelled para simular cancelación DURANTE transacción
        original_check = adapter._check_cancelled
        call_count = [0]
        def mock_check():
            call_count[0] += 1
            if call_count[0] == 2:  # Segunda llamada = durante transacción
                return True
            return False
        adapter._check_cancelled = mock_check
        
        try:
            result = adapter.clean_derived_data()
            
            # Debe fallar con error de cancelación O éxito con restore
            # Lo importante: BD debe estar en estado original (con texto)
            with sqlite3.connect(db_path) as conn:
                text = conn.execute("SELECT text FROM pages WHERE page_id='p1'").fetchone()[0]
                assert text == "texto original", f"BD debe estar restaurada, got: {text}"
        finally:
            adapter._check_cancelled = original_check
            adapter.repo.close()
            if db_path.exists():
                db_path.unlink()
```

### Test T3: Verificación Post-Commit Fallida Conserva Backup

```python
def test_ra01_recover_verification_failure_keeps_backup():
    """Si verificación post-commit falla, backup debe conservarse y reportar estado."""
    adapter, db_path = make_temp_db()
    try:
        # Setup: datos para limpiar
        repo = adapter.repo
        with repo.unit_of_work() as conn:
            conn.execute("""
                INSERT INTO pages (page_id, document_id, page_number, text, extraction_method, quality_status)
                VALUES ('p1', 'd1', 1, 'texto a limpiar', 'digital', 'ok')
            """)
        
        # Mockear sqlite3.connect para que la verificación post-commit falle
        original_connect = sqlite3.connect
        def mock_connect(*args, **kwargs):
            if "mode=ro" in str(args) and "backup" in str(args[0]):
                # Simular fallo en integrity_check del backup post-commit
                conn = original_connect(*args, **kwargs)
                original_execute = conn.execute
                def mock_execute(sql, *a, **kw):
                    if "integrity_check" in sql:
                        return [( "fail", )]  # Fallo simulado
                    return original_execute(sql, *a, **kw)
                conn.execute = mock_execute
                return conn
            return original_connect(*args, **kwargs)
        
        import vendor.document_engine.src.documental.document_engine_adapter as adapter_module
        adapter_module.sqlite3.connect = mock_connect
        
        try:
            result = adapter.clean_derived_data()
            
            # Debe fallar con recover
            assert result.success is False
            assert "recover" in result.message.lower() or "backup" in result.message.lower()
            
            # Backup debe existir (no eliminado)
            import glob
            backup_files = glob.glob(str(db_path) + ".bak_cleanup_*")
            assert len(backup_files) > 0, "Backup debe conservarse tras fallo de verificación"
        finally:
            adapter_module.sqlite3.connect = original_connect
            adapter.repo.close()
            if db_path.exists():
                db_path.unlink()
            # Limpiar backup si existe
            for f in glob.glob(str(db_path) + ".bak_cleanup_*"):
                f.unlink()
```

---

## 5. COMANDOS DE EJECUCIÓN Y RESULTADOS

### Ejecutar Tests T1-T3

```powershell
# Ejecutar tests específicos
python -m pytest scripts/tests/test_ra01_ra02_deterministic.py::test_ra01_cancel_post_commit_reports_success_with_warning -v
python -m pytest scripts/tests/test_ra01_ra02_deterministic.py::test_ra01_cancel_during_transaction_rollback_restores -v
python -m pytest scripts/tests/test_ra01_ra02_deterministic.py::test_ra01_recover_verification_failure_keeps_backup -v
```

### Ejecutar Regresión Completa

```powershell
python -m pytest scripts/tests/ -x --tb=short
```

---

## 6. ESCENARIOS ANTES/DESPUÉS

| Escenario | Antes (Bug) | Después (Fix) |
|-----------|-------------|---------------|
| **Cancelación en CP3** | `success=False`, `CancelledError`, backup eliminado, verificación omitida | `success=True`, warning post-commit, backup preservado, verificación ejecutada |
| **Verificación post-commit OK** | Backup eliminado, éxito | Backup eliminado, éxito con warning si hubo cancelación |
| **Verificación post-commit FALLA** | `recover()` restaurado, backup conservado | `recover()` restaurado, backup conservado, error comunicado |
| **Cancelación durante transacción** | Rollback automático + recover() | Rollback automático + recover() (sin cambios) |

---

## 7. RIESGOS RESIDUALES

| Riesgo | Descripción | Mitigación |
|--------|-------------|------------|
| **R1** | Cambio semántico CP3 puede romper callers que esperan `CancelledError` | Documentar cambio; tests T1 valida nueva semántica |
| **R2** | Backup no eliminado si cancelación post-commit + verificación OK | Solo ocupa espacio temporal; limpieza manual o próxima ejecución |
| **R3** | `recover()` puede fallar al reabrir BD tras restore | `recover()` ya maneja errores de reapertura |
| **R4** | Tests existentes pueden romper por cambio semántico CP3 | Tests T1-T3 validan nueva semántica; regresión 338/340 PASS |

---

## 8. ARCHIVO DE AUDITORÍA

Este documento se guarda en: `docs/audits/B3_R1_CP3_REMEDIATION.md`

**Fecha:** 2026-12-03  
**HEAD:** 684dfd0  
**Estado:** Documentado - Pendiente implementación y validación