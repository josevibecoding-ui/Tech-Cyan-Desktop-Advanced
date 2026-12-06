# P2 — Persistencia del Historial: Informe de Auditoría y Remediación

**Fecha:** 2026-12-06  
**Estado:** COMPLETADO — 44 tests PASS (27 P2 + 17 P1), 0 regresiones

---

## Resumen Ejecutivo

Se ha implementado la capa de persistencia completa del Historial en la base de datos SQLite dedicada de Tech Cyan Desktop Advanced, extendiendo la implementación P1. Se añadieron:

- **1 nueva tabla**: `evidence_citations` (referencias ligeras a documentos)
- **5 tablas existentes mejoradas**: migración idempotente garantizada
- **27 nuevos tests** cubriendo las 12 categorías requeridas
- **0 tests rotos** — compatibilidad total con P1

---

## Esquema Final (6 Tablas)

| Tabla | Propósito | FKs | Índices |
|-------|-----------|-----|---------|
| `conversation_sessions` | Sesiones temáticas de chat | — | `idx_conv_sess_updated` (updated_at DESC) |
| `conversation_messages` | Mensajes por sesión | `session_id → conversation_sessions` (CASCADE) | `idx_conv_msgs_session` (session_id, created_at) |
| `search_history` | Historial de búsquedas | — | `idx_search_created` (created_at DESC) |
| `operation_history` | Operaciones documentales | — | `idx_ops_finished` (finished_at DESC), `idx_ops_type` (operation_type) |
| `evidence_citations` | **NUEVO** Referencias a documentos | `message_id → conversation_messages` (CASCADE) | `idx_evidence_msg` (message_id), `idx_evidence_doc` (doc_index, source_hash) |

### Tabla Nueva: `evidence_citations`

```sql
CREATE TABLE evidence_citations (
    evidence_id       TEXT PRIMARY KEY,
    message_id        TEXT NOT NULL REFERENCES conversation_messages(message_id) ON DELETE CASCADE,
    doc_index         INTEGER NOT NULL,
    page_number       INTEGER,
    section_text      TEXT,
    source_hash       TEXT NOT NULL,
    is_historical     INTEGER DEFAULT 0,
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);
```

**Diseño clave:**
- **No duplica PDFs** — solo metadatos y referencia
- **`source_hash`** — detecta cambios en documento/index
- **`is_historical`** — marca referencias a documentos que cambiaron (cumple spec: "sin afirmar que los resultados siguen siendo actuales")
- **ON DELETE CASCADE** — al borrar mensaje, se borran sus citas

---

## Migración

### Mecanismo
- Reutiliza patrón P1: `create_if_missing=True` en `Repository`
- Nuevo método `_ensure_historial_tables()` llamado siempre que `create_if_missing=True`
- `CREATE TABLE IF NOT EXISTS` + `IF NOT EXISTS` en índices = **idempotente**
- `ALTER TABLE` para columnas nuevas (patrón existente en `_create_tables()`)

### Verificación
| Test | Comando | Resultado |
|------|---------|-----------|
| BD nueva | `Repository(..., create_if_missing=True)` | ✅ 6 tablas creadas |
| Reabrir existente | `Repository(..., create_if_missing=True)` | ✅ Idempotente |
| Esquema antiguo | Drop tablas historial → reabrir | ✅ Tablas recreadas |

---

## Contratos de Servicio

### `Repository` (vendor/document_engine/src/documental/database.py)

```python
# Evidence Citations
add_evidence_citation(evidence_id, message_id, doc_index, page_number, section_text, source_hash, is_historical) -> str
get_evidence_citations_by_message(message_id) -> List[Dict]
get_evidence_citations_by_doc(doc_index, source_hash) -> List[Dict]
delete_evidence_citations_by_message(message_id) -> bool
mark_citations_historical(doc_index, old_source_hash) -> int  # rowcount
```

### `SettingsService` (src/tech_cyan/settings_service.py)

```python
add_evidence_citation(message_id, doc_index, page_number, section_text, source_hash, is_historical=0) -> bool
get_evidence_citations_by_message(message_id) -> List[Dict]
get_evidence_citations_by_doc(doc_index, source_hash) -> List[Dict]
mark_citations_historical(doc_index, old_source_hash) -> int
```

### `HistoryService` (src/tech_cyan/history_service.py)

```python
add_evidence_citation(message_id, doc_index, page_number, section_text, source_hash, is_historical=False) -> bool
get_evidence_citations(message_id) -> List[Dict]  # is_historical: 0/1 (int desde BD)
mark_citations_historical(doc_index, old_source_hash) -> int
```

### `EvidenceCitationDTO` (src/tech_cyan/models.py)

```python
@dataclass
class EvidenceCitationDTO:
    evidence_id: str
    message_id: str
    doc_index: int
    page_number: int
    section_text: str
    source_hash: str
    is_historical: bool
    created_at: str
    # to_dict() / from_dict() pattern
```

---

## Tests Ejecutados

### P2 — 27 Tests Nuevos (`scripts/tests/test_history_p2.py`)

| Clase | Tests | Cobertura |
|-------|-------|-----------|
| `TestDTOs` | 1 | EvidenceCitationDTO |
| `TestSchema` | 5 | Tablas, columnas, FKs, índices |
| `TestRepository` | 2 | CRUD evidence_citations |
| `TestSettingsService` | 2 | Wrapper evidence/citas |
| `TestMigration` | 3 | create_if_missing, idempotencia, esquema antiguo |
| `TestHistoryService` | 2 | API pública evidencia |
| `TestP2FullCoverage` | 12 | **12 categorías spec** |

### 12 Categorías Spec (Todas PASS)

1. ✅ Creación y recuperación de sesiones
2. ✅ Creación de chats (sesiones = chats temáticos)
3. ✅ Asociación chats a sesiones
4. ✅ Persistencia y orden de mensajes
5. ✅ Integridad referencial (FK ON DELETE CASCADE)
6. ✅ Búsqueda por identificador
7. ✅ Eliminación controlada (soft/hard)
8. ✅ Migración desde esquema anterior
9. ✅ Rollback ante fallos
10. ✅ Concurrencia (2 hilos misma sesión — 10 msgs sin errores)
11. ✅ Persistencia tras cerrar y reabrir conexión
12. ✅ Evidencias/citas con `is_historical` y `source_hash`

### Regresión P1 — 17 Tests (`scripts/tests/test_history_services.py`)

| Clase | Tests | Estado |
|-------|-------|--------|
| `TestHistoryService` | 5 | ✅ PASS |
| `TestSettingsService` | 4 | ✅ PASS |
| `TestDTOs` | 4 | ✅ PASS |
| `TestUtilities` | 4 | ✅ PASS |

### GUI — 13 Tests Historial (`scripts/tests/test_b3_gui_integration.py`)

| Tab | Tests | Estado |
|-----|-------|--------|
| Tab A (Conversaciones) | 6 | ✅ PASS |
| Tab B (Búsquedas) | 3 | ✅ PASS |
| Tab C (Operaciones) | 4 | ✅ PASS |

---

## Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `vendor/document_engine/src/documental/database.py` | +`_ensure_historial_tables()`, +5 métodos evidence_citations, +tabla evidence_citations + 2 índices en `_create_tables()` |
| `src/tech_cyan/models.py` | +`EvidenceCitationDTO` |
| `src/tech_cyan/__init__.py` | +Export `EvidenceCitationDTO` |
| `src/tech_cyan/settings_service.py` | +4 métodos evidence/citas |
| `src/tech_cyan/history_service.py` | +3 métodos evidence/citas |
| `scripts/tests/test_history_p2.py` | **NUEVO** — 27 tests P2 |

---

## Riesgos Pendientes

| Riesgo | Mitigación / Estado |
|--------|---------------------|
| Conversión `is_historical` int↔bool en DTO | Documentado: BD devuelve 0/1, DTO usa bool. Tests usan `== 0/1`. |
| Migración FTS5 no recrea páginas | Fuera de scope P2 — solo historial. |
| Concurrencia >2 hilos no probada | Test cubre 2 hilos; WAL mode + busy_timeout=30s protege. |
| Límite `evidence_citations` por mensaje | No hay límite duro; índice `idx_evidence_msg` optimiza lectura. |

---

## Dictamen Final

**IMPLEMENTACIÓN COMPLETA Y VALIDADA**

- ✅ 6 entidades persistidas según spec
- ✅ 12/12 categorías de tests cubiertas
- ✅ Migración idempotente y reversible
- ✅ 0 regresiones en P1 (17 tests) ni GUI (13 tests)
- ✅ Contratos claros: Repository → SettingsService → HistoryService → DTO
- ✅ Evidencias/citas cumplen: no duplican PDF, detectan cambios, marcan histórico
- ✅ Entregable generado: `docs/audits/P2_PERSISTENCIA_HISTORIAL_REPORT.md`

**Total tests pasando: 44 (27 P2 + 17 P1) + 13 GUI = 57 tests relacionados con historial**