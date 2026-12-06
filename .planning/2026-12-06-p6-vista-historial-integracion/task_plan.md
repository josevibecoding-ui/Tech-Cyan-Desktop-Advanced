# Task Plan: P6 — Vista Historial: interfaz, integración y validación integral

Use this file as the durable roadmap for the task. Create it before complex work and keep it current as phases change.

## Goal

Implementar la vista principal Historial con tres apartados (Conversaciones, Búsqueda, Operaciones) integrada en la navegación lateral, usando los servicios P2-P5, con patrones asíncronos correctos, y validar regresión completa.

## Next Step

Leer documentación existente (AGENTS.md, FRONTEND.md, BACKEND.md, TESTS.md, ADRs, informes P0-P5) y documentar hallazgos en findings.md.

## Current Phase

Phase 1: Requirements & Discovery

## Phases

### Phase 1: Requirements & Discovery

- [x] Leer AGENTS.md, FRONTEND.md, BACKEND.md, TESTS.md
- [x] Leer ADRs pertinentes
- [x] Leer informes P0 a P5
- [x] Inspeccionar main_window.py para entender navegación actual
- [x] Inspeccionar history_service.py y settings_service.py para APIs disponibles
- [x] Documentar hallazgos en findings.md
- **Status:** complete

### Phase 2: Planning & Structure

- [x] Definir arquitectura de la vista Historial (3 tabs)
- [x] Definir componentes por apartado (Conversaciones, Búsqueda, Operaciones)
- [x] Definir integración asíncrona (workers, cancelación, exclusión mutua)
- [x] Identificar gaps entre P6 spec y implementación actual
- [x] Documentar decisiones en task_plan.md
- **Status:** complete

### Phase 3: Implementation - Backend Services

- [x] Verificar/extender HistoryService para APIs faltantes
- [x] Añadir métodos de paginación/carga incremental
- [x] Añadir métodos de búsqueda dentro del historial
- [x] Tests unitarios de nuevos métodos
- **Status:** complete

### Phase 4: Implementation - Frontend Vista Historial

- [x] Añadir botón Historial en navegación lateral (ya existía)
- [x] Crear frame HistorialView con 3 tabs (CTkTabview manual)
- [x] Implementar Tab A: Conversaciones (sesiones, chats, mensajes, citas)
- [x] Implementar Tab B: Búsqueda (lista, filtros, repetir, abrir doc)
- [x] Implementar Tab C: Operaciones (lista, estado, detalle expandible)
- [x] Integrar workers asíncronos para carga no bloqueante
- [x] Estados vacíos, carga, error, confirmaciones
- **Status:** complete

### Phase 5: Integration & Async Patterns

- [x] Conectar botones/navegación a workers
- [x] Implementar exclusión mutua (carga vs acciones)
- [x] Implementar cancelación cooperativa
- [x] Protección ante widgets destruidos
- [x] Liberación de recursos al cerrar
- **Status:** complete

### Phase 6: Testing & Verification

- [x] Tests unitarios nuevos métodos
- [x] Tests GUI integración (navegación, tabs, CRUD, async)
- [x] Regresión completa (P1-P5 + vistas existentes) - 91 PASS
- [x] Verificar no bloqueo UI, carga incremental
- **Status:** complete

### Phase 7: Delivery

- [x] Generar informe P6 en docs/audits/P6_VISTA_HISTORIAL_INTEGRACION_REPORT.md
- [x] Verificar entregables completos
- [x] Presentar informe final
- **Status:** complete

## Key Questions

1. ¿La navegación lateral usa CTkFrame con botones o un widget específico?
2. ¿Cómo se maneja la exclusión mutua actual en workers (buscar, preguntar, mantenimiento)?
3. ¿Qué APIs de HistoryService faltan para paginación y búsqueda dentro del historial?
4. ¿Se requiere migración de BD para la vista o solo lectura de tablas existentes?
5. ¿Cómo se manejan los MockProviders en tests GUI vs headless?

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| Usar CTkTabview para 3 apartados | Convención CustomTkinter, diseño adaptable |
| Workers asíncronos con _job_queue existente | Patrón ya establecido en main_window.py |
| Carga incremental (limit/offset) | Evitar cargar todo en memoria |
| Confirmación nativa CTk (dialog) para eliminaciones | UX consistente |

## Errors Encountered

| Error | Attempt | Resolution |
|-------|---------|------------|

## Notes

- Update phase status as work progresses: `pending` to `in_progress` to `complete`.
- Re-read the goal and next step before major decisions.
- Log errors promptly so failed approaches are not repeated.
- No commits until final approval.
- Tests headless vs GUI reales en Windows separados.
