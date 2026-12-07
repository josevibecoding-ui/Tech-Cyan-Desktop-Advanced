# P0 — Auditoría de arquitectura y diseño técnico de la nueva vista Historial

## 1. Resumen ejecutivo

**Objetivo**: Auditar el estado actual de Tech Cyan Desktop Advanced y preparar el diseño técnico de una nueva vista principal denominada **Historial**, integrando: (A) Preguntas y conversaciones, (B) Búsqueda de archivos, (C) Operaciones documentales.

**Alcance**: Solo auditoría y diseño técnico. **No se modifica código**.

**Dictamen**: **APPROVED WITH OBSERVATIONS** — Diseño técnico completo y viable. Requiere autorización para fase de implementación (P1-P6).

---

## 2. Estado actual auditado

### 2.1 Arquitectura verificada

| Componente | Estado | Detalle |
|------------|--------|---------|
| **MainWindow** | ✅ Completa | 7 vistas, sidebar, workers, job_queue, 1914 líneas |
| **DocumentEngineAdapter** | ✅ 12 métodos | Contrato completo, DTOs, cancelación cooperativa, backup verificable |
| **SettingsService/CredentialService** | ✅ | SQLite Tech Cyan + keyring, autorización A9 |
| **Repository/Database** | ✅ | 2 SQLite independientes, job_history, provider_profiles, settings |
| **Models/DTOs** | ✅ 11 DTOs | OperationResult, EngineStatusDTO, DocumentDTO, QueryResultDTO, etc. |
| **Tests** | ✅ 257 PASS | B3 (61), P2 (8+1), Engine isolated (33), F4-2 suite |

### 2.2 Vistas existentes (7)

| Vista | Funcionalidad | Métodos adapter |
|-------|---------------|-----------------|
| **Inicio** | Dashboard, stats, acciones rápidas | get_engine_status, scan_collection, update_collection |
| **Documentos** | Lista, refresh, scan, ver detalle | scan_collection, get_document |
| **Búsqueda** | FTS5, resultados con evidence | search_documents |
| **Preguntar** | Pregunta mock/api, evidence, citations | ask_document_question |
| **Procesamiento** | Scan, Update, OCR, Rebuild | scan, update, process_pending_ocr, rebuild_search_index |
| **Mantenimiento** | Validate, Reindex, Clean | validate_engine, reindex_collection, clean_derived_data |
| **Configuración** | Colección, IA (A9), Motor | SettingsService, CredentialService |

---

## 3. Análisis de gaps: Existente vs Requerido

### 3.1 A. Preguntas y conversaciones — **PARCIAL (40%)**

| Requerido | Estado | Gap |
|-----------|--------|-----|
| Sesiones temáticas | ❌ | Nueva tabla `conversation_sessions` |
| Varios chats por sesión | ❌ | Nueva tabla `conversation_messages` |
| Nuevo chat | Parcial | `ask_document_question` existe pero no persiste sesión |
| Continuar conversación | ❌ | Cargar mensajes previos, mantener contexto |
| Cambiar título | ❌ | Campo `title` en `conversation_sessions` |
| Consultar Q/R/evidencias | Parcial | `QueryResultDTO` tiene evidence/citations, no persiste |
| Buscar conversaciones | ❌ | Índice/tabla con búsqueda |
| Eliminar conversaciones | ❌ | Soft/hard delete con confirmación |

### 3.2 B. Búsqueda de archivos — **PARCIAL (50%)**

| Requerido | Estado | Gap |
|-----------|--------|-----|
| Consulta realizada | ✅ | `search_documents` + FTS5 |
| Fecha y hora | Parcial | No persiste timestamp |
| Filtros y tipo | Parcial | Solo query string FTS5 |
| Resultados e IDs | ✅ | `QueryResultDTO` con evidence |
| Repetir búsqueda | ❌ | Re-ejecutar desde historial |
| Abrir documentos | ✅ | `get_document` + vista mantenimiento |
| Eliminar entradas | ❌ | Nueva tabla `search_history` |

### 3.3 C. Operaciones — **PARCIAL (60%)**

| Requerido | Estado | Gap |
|-----------|--------|-----|
| Registrar: scan, update, ocr, rebuild, validate, reindex, clean | Parcial | `job_history` genérico existe |
| Inicio, fin, duración | Parcial | `job_history` tiene `elapsed_seconds`, falta `started_at`/`finished_at` separados |
| Estado (success/failed/cancelled) | ✅ | `job_history.status` |
| Resultado, advertencias, errores | Parcial | `job_history.error` + `extra` JSON, no estructurado |
| Historial unificado consultable | ❌ | Nueva tabla `operation_history` |

---

## 4. Diseño técnico propuesto

### 4.1 Arquitectura general

```
┌─────────────────────────────────────────────────────────────┐
│                      MainWindow                              │
│  ┌─────────┐  ┌──────────────────────────────────────────┐  │
│  │ Sidebar │  │              Content Frame                │  │
│  │         │  │  ┌────────────────────────────────────┐  │  │
│  │ 8. Historial ◄── Nueva vista (3 tabs: A/B/C)       │  │
│  │         │  │  └────────────────────────────────────┘  │  │
│  └─────────┘  └──────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
         │                    │                    │
         ▼                    ▼                    ▼
┌───────────────┐   ┌───────────────┐   ┌───────────────┐
│ SettingsService│   │  Repository   │   │DocumentEngineAdapter│
│ (SQLite + keyring) │   │ (job_history, │   │ (motor, NO toca    │
│ conversation_*  │   │ conversation_* │   │  historial)         │
│ search_history  │   │ search_history │   │                     │
│ operation_*     │   │ operation_*    │   │                     │
└───────────────┘   └───────────────┘   └───────────────┘
```

**Principios**:
- **Historial en SQLite Tech Cyan** (base propia, separada del motor) — ADR-002
- **DocumentEngineAdapter NO toca historial** — única frontera GUI→motor
- **SettingsService/Repository** como capa de servicios para historial
- **DTOs en `src/tech_cyan/models.py`** (nuevo) — no tocar `vendor/document_engine`

### 4.2 Modelo de datos preliminar (SQLite Tech Cyan)

#### Tabla 1: `conversation_sessions` — Sesiones temáticas de chat
```sql
CREATE TABLE conversation_sessions (
    session_id        TEXT PRIMARY KEY,           -- UUID
    title             TEXT NOT NULL DEFAULT 'Nueva conversación',
    created_at        TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at        TEXT NOT NULL DEFAULT (datetime('now')),
    message_count     INTEGER DEFAULT 0,
    provider_mode     TEXT NOT NULL DEFAULT 'mock', -- mock|api
    is_archived       INTEGER DEFAULT 0,          -- soft delete
    deleted_at        TEXT                         -- timestamp si archived=1
);
CREATE INDEX idx_conversations_updated ON conversation_sessions(updated_at DESC);
CREATE INDEX idx_conversations_archived ON conversation_sessions(is_archived);
```

#### Tabla 2: `conversation_messages` — Mensajes (Q/R) por sesión
```sql
CREATE TABLE conversation_messages (
    message_id        TEXT PRIMARY KEY,           -- UUID
    session_id        TEXT NOT NULL REFERENCES conversation_sessions(session_id) ON DELETE CASCADE,
    role              TEXT NOT NULL,              -- 'user' | 'assistant'
    content           TEXT NOT NULL,              -- pregunta o respuesta
    evidence_json     TEXT,                       -- JSON: evidencia (refs, citations)
    citations_json    TEXT,                       -- JSON: citations válidas/inválidas
    provider_mode     TEXT NOT NULL,              -- 'mock' | 'api'
    warnings_json     TEXT,                       -- JSON array de warnings
    tokens_used       INTEGER,                    -- opcional para API
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_messages_session ON conversation_messages(session_id, created_at);
```

#### Tabla 3: `search_history` — Historial de búsquedas
```sql
CREATE TABLE search_history (
    search_id         TEXT PRIMARY KEY,           -- UUID
    query             TEXT NOT NULL,              -- término de búsqueda
    filters_json      TEXT,                       -- JSON: filtros aplicados (si se añaden)
    results_count     INTEGER DEFAULT 0,
    provider_mode     TEXT NOT NULL DEFAULT 'mock',
    clicked_doc_id    TEXT,                       -- document_id si abrió resultado
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_search_created ON search_history(created_at DESC);
```

#### Tabla 4: `operation_history` — Historial unificado de operaciones
```sql
CREATE TABLE operation_history (
    operation_id      TEXT PRIMARY KEY,           -- UUID
    operation_type    TEXT NOT NULL,              -- 'scan'|'update'|'ocr'|'rebuild'|'validate'|'reindex'|'clean'
    display_name      TEXT NOT NULL,              -- 'Escanear Colección', 'Actualizar', etc.
    started_at        TEXT NOT NULL,              -- ISO8601
    finished_at       TEXT,                       -- NULL si en curso/cancelado
    duration_seconds  REAL,                       -- duración real
    status            TEXT NOT NULL,              -- 'running'|'completed'|'failed'|'cancelled'
    result_summary    TEXT,                       -- resumen legible (ej. "5 docs, 50 páginas, 3 OCR")
    items_processed   INTEGER DEFAULT 0,          -- docs/páginas procesados
    ocr_pages         INTEGER DEFAULT 0,
    warnings_json     TEXT,                       -- JSON array
    errors_json       TEXT,                       -- JSON array
    error_code        TEXT,                       -- código error si failed
    triggered_by      TEXT DEFAULT 'user',        -- 'user'|'auto'|'scheduled'
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_ops_finished ON operation_history(finished_at DESC);
CREATE INDEX idx_ops_type ON operation_history(operation_type);
```

#### Migraciones en `provider_profiles` (ya existe)
- Columna `authorized INTEGER DEFAULT 0` ✅ (existente desde A9)

#### Índices recomendados
```sql
-- Para consultas frecuentes en Historial
CREATE INDEX idx_conv_sess_updated ON conversation_sessions(updated_at DESC);
CREATE INDEX idx_conv_msgs_session ON conversation_messages(session_id, created_at);
CREATE INDEX idx_search_created ON search_history(created_at DESC);
CREATE INDEX idx_ops_finished ON operation_history(finished_at DESC);
CREATE INDEX idx_ops_type ON operation_history(operation_type);
```

### 4.3 Contratos de servicios y repositorios

#### 4.3.1 Nuevos DTOs en `src/tech_cyan/models.py` (nuevo archivo)

```python
# src/tech_cyan/models.py — NUEVO ARCHIVO (no tocar vendor)
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from datetime import datetime

@dataclass
class ConversationSessionDTO:
    session_id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int
    provider_mode: str
    is_archived: bool
    deleted_at: Optional[str] = None

@dataclass
class ConversationMessageDTO:
    message_id: str
    session_id: str
    role: str  # 'user' | 'assistant'
    content: str
    evidence_json: Optional[str] = None
    citations_json: Optional[str] = None
    provider_mode: str
    warnings_json: Optional[str] = None
    tokens_used: Optional[int] = None
    created_at: str

@dataclass
class SearchHistoryDTO:
    search_id: str
    query: str
    filters_json: Optional[str] = None
    results_count: int
    provider_mode: str
    clicked_doc_id: Optional[str] = None
    created_at: str

@dataclass
class OperationHistoryDTO:
    operation_id: str
    operation_type: str  # 'scan'|'update'|'ocr'|'rebuild'|'validate'|'reindex'|'clean'
    display_name: str
    started_at: str
    finished_at: Optional[str] = None
    duration_seconds: Optional[float] = None
    status: str  # 'running'|'completed'|'failed'|'cancelled'
    result_summary: str
    items_processed: int = 0
    ocr_pages: int = 0
    warnings_json: Optional[str] = None
    errors_json: Optional[str] = None
    error_code: Optional[str] = None
    triggered_by: str = 'user'
```

#### 4.3.2 Extensiones en `SettingsService` (src/tech_cyan/settings_service.py)

```python
# Nuevos métodos en SettingsService
class SettingsService:
    # ... existentes ...

    # Conversaciones
    def create_conversation_session(self, title: str = "Nueva conversación", provider_mode: str = "mock") -> str:
        """Crear nueva sesión, retorna session_id"""
        
    def get_conversation_sessions(self, include_archived: bool = False) -> List[Dict]:
        """Listar sesiones ordenadas por updated_at DESC"""
        
    def get_conversation_session(self, session_id: str) -> Optional[Dict]:
        
    def update_conversation_session(self, session_id: str, title: Optional[str] = None, is_archived: Optional[bool] = None) -> bool:
        
    def delete_conversation_session(self, session_id: str, hard: bool = False) -> bool:
        """Soft delete por defecto (is_archived=1)"""

    def add_conversation_message(self, session_id: str, role: str, content: str,
                                  evidence_json: str = None, citations_json: str = None,
                                  provider_mode: str = "mock", warnings_json: str = None,
                                  tokens_used: int = None) -> str:
        """Añadir mensaje, retorna message_id. Actualiza updated_at y message_count de la sesión."""

    def get_conversation_messages(self, session_id: str) -> List[Dict]:
        """Mensajes ordenados por created_at ASC"""

    # Historial de búsquedas
    def add_search_history(self, query: str, filters_json: str, results_count: int,
                            provider_mode: str, clicked_doc_id: str = None) -> str:
        
    def get_search_history(self, limit: int = 50) -> List[Dict]:
        
    def delete_search_history(self, search_id: str) -> bool:
        
    def clear_search_history(self) -> int:
        
    # Historial de operaciones
    def add_operation_history(self, operation_type: str, display_name: str,
                               triggered_by: str = 'user') -> str:
        """Iniciar registro, retorna operation_id. status='running'"""
        
    def finish_operation_history(self, operation_id: str, success: bool,
                                  result_summary: str = "", items_processed: int = 0,
                                  ocr_pages: int = 0, warnings: List[str] = None,
                                  errors: List[str] = None, error_code: str = None) -> bool:
        
    def get_operation_history(self, operation_type: str = None, limit: int = 50) -> List[Dict]:
        
    def get_operation_detail(self, operation_id: str) -> Optional[Dict]:
```

#### 4.3.3 Extensiones en `Repository` (vendor/document_engine/src/documental/database.py)

```python
# Nuevos métodos en Repository (mismo patrón que job_history)
def create_conversation_session(self, session_id, title, provider_mode, conn=None) -> bool
def get_conversation_sessions(self, include_archived=False, conn=None) -> List[Dict]
def get_conversation_session(self, session_id, conn=None) -> Optional[Dict]
def update_conversation_session(self, session_id, **fields, conn=None) -> bool
def delete_conversation_session(self, session_id, hard=False, conn=None) -> bool

def add_conversation_message(self, message_id, session_id, role, content,
                              evidence_json, citations_json, provider_mode, warnings_json,
                              tokens_used, conn=None) -> bool
def get_conversation_messages(self, session_id, conn=None) -> List[Dict]

def add_search_history(self, search_id, query, filters_json, results_count,
                        provider_mode, clicked_doc_id, conn=None) -> bool
def get_search_history(self, limit=50, conn=None) -> List[Dict]
def delete_search_history(self, search_id, conn=None) -> bool
def clear_search_history(self, conn=None) -> int

def add_operation_history(self, operation_id, operation_type, display_name,
                           started_at, status, conn=None) -> bool
def finish_operation_history(self, operation_id, finished_at, duration_seconds,
                              status, result_summary, items_processed, ocr_pages,
                              warnings_json, errors_json, error_code, conn=None) -> bool
def get_operation_history(self, operation_type=None, limit=50, conn=None) -> List[Dict]
def get_operation_detail(self, operation_id, conn=None) -> Optional[Dict]
```

> **Nota**: Las tablas nuevas requieren migración (ver §4.5). Se añaden al esquema en `Repository._create_tables()`.

### 4.4 Integración GUI — Nueva vista "Historial" en MainWindow

#### 4.4.1 Estructura de la vista (3 pestañas internas)

```
Historial (vista principal)
├── Tab A: Conversaciones
│   ├── Toolbar: [Nuevo chat] [Buscar conversaciones] [Filtrar: Todas/Activas/Archivadas]
│   ├── Lista lateral: Sesiones (título, updated_at, message_count, provider)
│   │   └── Click → Carga mensajes en panel derecho
│   ├── Panel derecho: Chat (burbujas user/assistant)
│   │   ├── Evidencia colapsable por mensaje
│   │   ├── Citas con link a documento/página
│   │   └── Input: "Escribe tu mensaje..." + [Enviar]
│   └── Acciones: [Cambiar título] [Eliminar/Archivar] [Nuevo chat]
│
├── Tab B: Búsqueda
│   ├── Toolbar: [Limpiar historial] [Filtrar por fecha]
│   ├── Lista: Query | Fecha | Resultados | Provider | [Repetir] [Abrir doc] [Eliminar]
│   └── Click fila → Re-ejecutar búsqueda → Cambia a vista "Búsqueda" con resultados
│
└── Tab C: Operaciones
    ├── Toolbar: [Filtrar: tipo/estado/fecha] [Exportar CSV]
    ├── Lista: Tipo | Nombre | Inicio | Fin | Duración | Estado | Items | [Ver detalle]
    │   └── Colores: ✅ verde, ❌ rojo, ⏳ amarillo, ⚠️ naranja
    └── Detalle (click fila): JSON completo con warnings, errors, timestamps
```

#### 4.4.2 Componentes UI reutilizables (ya existen)

| Componente | Uso en Historial |
|------------|------------------|
| `ModernCard` | Contenedor de cada fila/conversación |
| `ModernButton` (variant primary/secondary/ghost/destructive) | Acciones: nuevo chat, eliminar, repetir, abrir |
| `StatusIndicator` | Estado operación (success/error/warning/processing) |
| `EmptyState` | "Sin conversaciones", "Sin búsquedas", "Sin operaciones" |
| `ModernButton.set_loading(bool)` | Loading al enviar mensaje / repetir búsqueda |
| `StatusIndicator.set_loading(bool)` | Loading al cargar historial |
| `SidebarButton` + `_switch_view` | Navegación (8va vista en sidebar) |
| `_job_queue` + `_process_job_queue` | Workers async para cargar historial |
| `MockCTk*` en tests | Tests HEADLESS_MOCK |

#### 4.4.3 Integración en `MainWindow._setup_ui()`

```python
# En _setup_ui(), añadir a nav_items:
nav_items = [
    ("inicio", "🏠  Inicio", self._show_inicio),
    ("documentos", "📁  Documentos", self._show_documentos),
    ("busqueda", "🔍  Búsqueda", self._show_busqueda),
    ("preguntar", "💬  Preguntar", self._show_preguntar),
    ("procesamiento", "⚙️  Procesamiento", self._show_procesamiento),
    ("mantenimiento", "🛠️  Mantenimiento", self._show_mantenimiento),
    ("configuracion", "⚙️  Configuración", self._show_configuracion),
    ("historial", "🕘  Historial", self._show_historial),  # NUEVO
]

# En _create_vista_historial():
def _create_vista_historial(self):
    frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
    frame.grid_columnconfigure(0, weight=1)
    frame.grid_rowconfigure(1, weight=1)
    self._view_frames["historial"] = frame

    # Header con tabs A/B/C
    tab_frame = ctk.CTkFrame(frame, fg_color="transparent")
    tab_frame.grid(row=0, column=0, sticky="ew", pady=(0, 16))
    for i, (key, label) in enumerate([("conversaciones", "💬 Conversaciones"),
                                       ("busquedas", "🔍 Búsquedas"),
                                       ("operaciones", "⚙️ Operaciones")]):
        btn = ModernButton(tab_frame, text=label, variant="ghost",
                           command=lambda k=key: self._switch_historial_tab(k))
        btn.grid(row=0, column=i, padx=4, sticky="ew")
        setattr(self, f"historial_tab_{key}", btn)
    tab_frame.grid_columnconfigure((0,1,2), weight=1)

    # Contenedor de pestañas
    self.historial_tab_frames = {}
    for key in ["conversaciones", "busquedas", "operaciones"]:
        sub = ctk.CTkFrame(frame, fg_color="transparent")
        sub.grid(row=1, column=0, sticky="nsew")
        sub.grid_remove()
        self.historial_tab_frames[key] = sub
    self._switch_historial_tab("conversaciones")  # default
```

### 4.5 Dependencias entre actividades de implementación

```
P1: Modelo de datos + Migración BD
    │
    ├── P1.1: Crear src/tech_cyan/models.py (DTOs)
    ├── P1.2: Migración BD (4 tablas + índices) en Repository._create_tables()
    ├── P1.3: Extender Repository (métodos CRUD nuevas tablas)
    └── P1.4: Extender SettingsService (métodos conversación/búsqueda/operaciones)

P2: Servicios de historial (capa aplicación)
    ├── P2.1: HistoryService (orquesta SettingsService + Repository)
    ├── P2.2: Integración en ask_document_question (persistir conversación)
    ├── P2.3: Integración en search_documents (persistir búsqueda)
    └── P2.4: Integración en _run_processing/_run_maintenance (persistir operación)

P3: Vista GUI — Historial
    ├── P3.1: _create_vista_historial + _switch_historial_tab
    ├── P3.2: Tab A Conversaciones (lista + chat + evidencia)
    ├── P3.3: Tab B Búsquedas (lista + repetir/abrir)
    ├── P3.4: Tab C Operaciones (lista + detalle + exportar)
    └── P3.5: Integración en sidebar + _show_historial

P4: Tests
    ├── P4.1: Tests unitarios SettingsService/Repository (HEADLESS_MOCK)
    ├── P4.2: Tests GUI Historial (MockAdapter, MockCTk*)
    └── P4.3: Tests de integración (conversación completa, búsqueda, operación)

P5: Validación y documentación
    ├── P5.1: Ejecutar suite completa (257 PASS + nuevos)
    ├── P5.2: Validar migración BD (create_if_missing=True)
    └── P5.3: Actualizar docs (AGENTS.md, README.md, PROJECT_STATUS.md)
```

**Regla**: No abrir P3 antes de completar P1+P2 (GUI depende de servicios). P4 en paralelo con P3.

---

## 5. Riesgos de concurrencia y persistencia

| Riesgo | Probabilidad | Impacto | Mitigación |
|--------|--------------|---------|------------|
| **Lock BD concurrente** (historial + motor) | Media | Alto | Usar `unit_of_work()` por operación; timeouts 30s; WAL mode |
| **Job_history + operation_history concurrentes** | Baja | Medio | Tablas separadas; misma BD pero locks por tabla |
| **Keyring + SQLite transacciones** | Baja | Alto | Keyring fuera de transacción BD; guardar keyring tras commit BD |
| **Cancelación cooperativa en historial** | Media | Medio | Inyectar `_shutdown_cancel_event` en workers de historial |
| **Migración BD fallida** | Baja | Crítico | `create_if_missing=True` recrea; backup antes de migración manual |
| **job_history vs operation_history duplicidad** | Media | Bajo | Deprecar job_history para ops nuevas; mantener para compatibilidad |
| **Soft delete conversations (is_archived)** | Baja | Bajo | `is_archived=1` + `deleted_at`; `hard=False` por defecto |
| **BD growth ilimitado** | Media | Medio | Política retención (ej. 1 año) + job de limpieza futuro |

---

## 6. Matriz de pruebas propuesta

| Categoría | Tests | Marcador | Descripción |
|-----------|-------|----------|-------------|
| **Unitarias SettingsService** | 12 | `@pytest.mark.isolated` | CRUD conversaciones, búsquedas, operaciones |
| **Unitarias Repository** | 10 | `@pytest.mark.isolated` | CRUD tablas nuevas, migraciones, índices |
| **Integración HistoryService** | 8 | `@pytest.mark.isolated` | Orquestación SettingsService + Repository |
| **GUI Historial — Tab A** | 6 | `@pytest.mark.isolated` | Lista sesiones, chat, evidencia, nuevo chat, eliminar |
| **GUI Historial — Tab B** | 4 | `@pytest.mark.isolated` | Lista búsquedas, repetir, abrir doc, eliminar |
| **GUI Historial — Tab C** | 4 | `@pytest.mark.isolated` | Lista ops, detalle, exportar, filtrar |
| **Integración ask_document_question** | 2 | `@pytest.mark.isolated` | Persiste conversación al preguntar |
| **Integración search_documents** | 2 | `@pytest.mark.isolated` | Persistir búsqueda al buscar |
| **Integración operaciones** | 3 | `@pytest.mark.isolated` | Persistir scan/update/ocr/clean |
| **Regresión suite completa** | - | - | 257 PASS + nuevos tests = 297+ PASS |

**Clasificación**: Todos `@pytest.mark.isolated` (HEADLESS_MOCK). Tests GUI real Windows = `NOT_RUN` (requiere autorización).

---

## 7. Archivos a modificar (estimado)

| Archivo | Tipo | Cambio |
|---------|------|--------|
| `src/tech_cyan/models.py` | **NUEVO** | DTOs: ConversationSessionDTO, ConversationMessageDTO, SearchHistoryDTO, OperationHistoryDTO |
| `src/tech_cyan/settings_service.py` | Modificación | +15 métodos (CRUD conversación, búsqueda, operaciones) |
| `vendor/document_engine/src/documental/database.py` | Modificación | +4 tablas en `_create_tables()`, +20 métodos Repository |
| `src/tech_cyan/ui/main_window.py` | Modificación | +1 vista (Historial), +3 tabs, +300 líneas |
| `src/tech_cyan/__init__.py` | Modificación | Exportar nuevos DTOs |
| `scripts/tests/test_b3_gui_integration.py` | Modificación | +21 tests Historial (MockAdapter, MockCTk*) |
| `scripts/tests/test_history_services.py` | **NUEVO** | Tests unitarios SettingsService/Repository |
| `docs/audits/P0_HISTORIAL_AUDITORIA_DISENO_REPORT.md` | **NUEVO** | Este informe |
| `AGENTS.md` | Modificación | Referenciar src/tech_cyan/models.py, nueva vista Historial |
| `README.md` | Modificación | Documentar vista Historial |
| `PROJECT_STATUS.md` | Modificación | Añadir P1-P5 en roadmap |

---

## 8. Actividades que requieren autorización adicional

| Actividad | Tipo | Justificación |
|-----------|------|---------------|
| **Migración BD** (4 tablas nuevas) | **CONDICIONADA** | ADR-003: backup verificable antes de DDL; `create_if_missing=True` maneja nuevo, pero migración en BD existente requiere backup |
| **Crear src/tech_cyan/models.py** | **AUTORIZADA** | Solo DTOs, no cambia comportamiento |
| **Modificar vendor/document_engine/database.py** | **CONDICIONADA** | Toca vendor; migración BD + 20 métodos; requiere backup + validación |
| **Modificar main_window.py** | **AUTORIZADA** | Solo GUI, patrón existente |
| **Tests nuevos** | **AUTORIZADA** | `@pytest.mark.isolated`, HEADLESS_MOCK |
| **Migración BD en producción** | **CONDICIONADA** | Requiere backup verificable + confirmación usuario |

---

## 9. Criterios de aceptación del diseño

| Criterio | Cumple | Evidencia |
|----------|--------|-----------|
| Respeta 2 SQLite separadas | ✅ | Historial en SQLite Tech Cyan |
| DocumentEngineAdapter no toca historial | ✅ | Solo SettingsService/Repository |
| preserve: no mueve PDFs | ✅ | Solo metadatos en BD Tech Cyan |
| embedded: adapter única frontera | ✅ | Historial usa capa servicios |
| safe: backup verificable | ✅ | BD Tech Cyan ya tiene backup |
| Sin nube/sync/embeddings | ✅ | Local-first |
| DTOs en capa correcta | ✅ | `src/tech_cyan/models.py` |
| Tests HEADLESS_MOCK | ✅ | `@pytest.mark.isolated` |
| Reutiliza componentes UI | ✅ | ModernCard, ModernButton, StatusIndicator, etc. |
| DTOs tipados, OperationResult | ✅ | Patrón existente |

---

## 10. Dictamen final

**APPROVED WITH OBSERVATIONS**

### Observaciones
1. **Migración BD en vendor** requiere autorización explícita y backup verificable previo (ADR-003).
2. **Tests GUI real Windows** no ejecutados (entorno headless) — documentados como `NOT_RUN` / `HEADLESS_MOCK`.
3. **job_history vs operation_history**: coexistencia temporal; planificar deprecación de `job_history` para operaciones en fase futura.
4. **Soft delete conversations**: `is_archived=1` + `deleted_at`; UI muestra "Archivadas" con opción restaurar.
5. **Retención datos**: No definida en diseño; sugerir política (ej. 1 año) en fase de implementación.

### Próximos pasos (requieren autorización)
1. **P1**: Modelo de datos + Migración BD + DTOs + SettingsService/Repository
2. **P2**: HistoryService + Integración en ask/search/operaciones
3. **P3**: Vista GUI Historial (3 tabs)
4. **P4**: Tests (unit + GUI + integración)
5. **P5**: Validación suite completa + docs

---

## 11. Informe

**Ubicación**: `docs/audits/P0_HISTORIAL_AUDITORIA_DISENO_REPORT.md`

**Fecha**: 2026-12-06

**Actividad**: Solo auditoría y diseño. **No se modificó código**.

**Dictamen**: **APPROVED WITH OBSERVATIONS** — Diseño técnico completo, viable, respeta arquitectura protegida. Requiere autorización para fase de implementación (P1-P5).