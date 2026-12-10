"""Adaptador de contrato para las pruebas F4-1 (SOLO TEST).

Las pruebas históricas invocaban `_run_maintenance(operation, confirmed=False)` y
`_display_maintenance_result((operation, result))`. El contrato actual es
`_run_maintenance(operation, display_name, op_func)` y
`_display_maintenance_result((operation, display_name, result))`.

Este módulo traduce la forma antigua a la actual y delega SIEMPRE al método
productivo real. No reimplementa lógica de `main_window.py`.

Nota sobre `confirmed`: en el contrato antiguo era una bandera que NO concedía
autorización (la autorización era un token aparte). Se ignora a propósito para
preservar T04 (sin token => error) y T05 (con token => ejecución).
"""

from tech_cyan.ui.main_window import MainWindow

DISPLAY_NAMES = {
    "validate_engine": "Validar Motor",
    "reindex_collection": "Reindexar Colección",
    "clean_derived_data": "Limpiar Datos Derivados",
}

_ADAPTER_METHODS = {
    "validate_engine": "validate_engine",
    "reindex_collection": "reindex_collection",
    "clean_derived_data": "clean_derived_data",
}


def run_maintenance(obj, operation, confirmed=False):
    """Contrato antiguo -> `_run_maintenance` real (3 argumentos)."""
    del confirmed  # véase la nota del módulo: no concede autorización
    adapter = getattr(obj, "adapter", None)
    op_func = getattr(adapter, _ADAPTER_METHODS[operation], None) if adapter else None
    return MainWindow._run_maintenance(
        obj, operation, DISPLAY_NAMES[operation], op_func)


def history_service_stub():
    """Doble mínimo de `HistoryService` para los dobles de `MainWindow`."""
    from unittest.mock import Mock
    svc = Mock()
    svc.add_operation_history.return_value = True
    svc.mark_operation_running.return_value = True
    svc.mark_operation_completed.return_value = True
    svc.mark_operation_failed.return_value = True
    return svc


def display_result(obj, data):
    """Contrato antiguo -> `_display_maintenance_result` real (tupla de 4)."""
    if len(data) == 2:
        operation, result = data
        data = (operation, DISPLAY_NAMES.get(operation, operation), result, None)
    elif len(data) == 3:
        operation, display_name, result = data
        data = (operation, display_name, result, None)
    return MainWindow._display_maintenance_result(obj, data)
