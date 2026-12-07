"""Configuración de logging para Tech Cyan Desktop Advanced.

Configuración centralizada con:
- RotatingFileHandler (2 MB x 5 archivos) en logs_dir del motor
- UTF-8 encoding
- Formato con timestamp, nivel, logger, hilo y operation_id (contextvars)
- Redacción de secretos en el Formatter (claves sk-..., Bearer tokens, Authorization, api_key, URLs)
- Idempotente: llamar dos veces no duplica handlers
- Hooks para excepciones no capturadas: sys.excepthook, threading.excepthook, Tk report_callback_exception
- Nivel por defecto INFO; DEBUG vía TECH_CYAN_LOG_LEVEL
- Idempotente: llamarlo dos veces no duplica handlers
"""

from __future__ import annotations

import contextlib
import logging
import logging.handlers
import os
import re
import sys
import threading
import time
import traceback
import contextvars
from pathlib import Path
from typing import Optional

# Context variable para operation_id
operation_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("operation_id", default=None)


def get_operation_id() -> Optional[str]:
    """Obtener el operation_id actual del contexto."""
    return operation_id_var.get()


def set_operation_id(operation_id: Optional[str]) -> contextvars.Token:
    """Establecer el operation_id en el contexto actual.
    
    Returns:
        Token para restaurar el valor anterior con reset_operation_id()
    """
    return operation_id_var.set(operation_id)


def reset_operation_id(token: contextvars.Token) -> None:
    """Restaurar el operation_id anterior usando el token."""
    operation_id_var.reset(token)


# Context manager for operation logging with operation_id
@contextlib.contextmanager
def operation_log(logger: logging.Logger, op_name: str, **extra_fields):
    """Context manager que registra inicio/fin de operación con operation_id.
    
    Args:
        logger: Logger a usar
        op_name: Nombre de la operación (ej: "navegacion", "busqueda", "mantenimiento")
        extra_fields: Campos adicionales para el log de inicio (nivel INFO)
        
    Uso:
        with operation_log(logger, "busqueda", query_len=len(query)) as op_id:
            # hacer trabajo
            pass
        # Se loggea automáticamente fin con duración y resultado
    """
    import uuid
    op_id = f"{op_name}-{uuid.uuid4().hex[:8]}"
    token = set_operation_id(op_id)
    start = time.perf_counter()
    try:
        # Log inicio
        fields = {"operation": op_name, "operation_id": op_id}
        fields.update(extra_fields)
        logger.info(f"INICIO {op_name.upper()}: {fields}")
        yield op_id
    except Exception as e:
        duration = time.perf_counter() - start
        logger.error(f"ERROR {op_name.upper()}: operation_id={op_id} duracion={duration:.3f}s error={type(e).__name__}")
        raise
    else:
        duration = time.perf_counter() - start
        logger.info(f"FIN {op_name.upper()}: operation_id={op_id} duracion={duration:.3f}s ok=True")
    finally:
        reset_operation_id(token)


def generate_operation_id(prefix: str = "op") -> str:
    """Genera un operation_id único con prefijo."""
    import uuid
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


# Regex patterns para redacción de secretos
SECRET_PATTERNS = [
    # API keys tipo sk-...
    (re.compile(r'\b(sk-[a-zA-Z0-9]{20,})\b'), 'sk-***'),
    # Bearer tokens
    (re.compile(r'\b(Bearer\s+)[a-zA-Z0-9\._\-]{20,}\b'), r'\1***'),
    # Authorization headers
    (re.compile(r'(Authorization\s*[=:]\s*["\']?)\s*([a-zA-Z0-9\._\-]{10,})', re.IGNORECASE), r'\1***'),
    # api_key=..., api_key = ..., "api_key": "..."
    (re.compile(r'(api_key\s*[=:]\s*["\']?)([a-zA-Z0-9_\-]{5,})', re.IGNORECASE), r'\1***'),
    # api_key en query strings
    (re.compile(r'([?&]api_key=)([^&\s]{5,})', re.IGNORECASE), r'\1***'),
    # Bearer en query strings
    (re.compile(r'([?&]bearer=)[a-zA-Z0-9\._\-]{20,}', re.IGNORECASE), r'\1***'),
    # Tokens JWT (tres partes separadas por puntos)
    (re.compile(r'\beyJ[a-zA-Z0-9\-_]+\.[a-zA-Z0-9\-_]+\.[a-zA-Z0-9\-_]+\b'), '***JWT***'),
    # Generic password/secret patterns
    (re.compile(r'(password\s*[=:]\s*["\']?)([^\s"\']{4,})', re.IGNORECASE), r'\1***'),
    (re.compile(r'(secret\s*[=:]\s*["\']?)([^\s"\']{4,})', re.IGNORECASE), r'\1***'),
    (re.compile(r'(token\s*[=:]\s*["\']?)([^\s"\']{10,})', re.IGNORECASE), r'\1***'),
]


class SecretRedactingFormatter(logging.Formatter):
    """Formatter que redacta secretos en el mensaje final (incluyendo tracebacks)."""
    
    def format(self, record: logging.LogRecord) -> str:
        # Formatear el mensaje original
        original = super().format(record)
        
        # Redactar secretos en el mensaje formateado
        redacted = original
        for pattern, replacement in SECRET_PATTERNS:
            redacted = re.sub(pattern, replacement, redacted)
        
        return redacted


class OperationIdFilter(logging.Filter):
    """Filtro que añade operation_id al record desde contextvars."""
    
    def filter(self, record: logging.LogRecord) -> bool:
        record.operation_id = get_operation_id() or "-"
        return True


class TkExceptionFilter(logging.Filter):
    """Filtro que añade información de excepción de Tk si está disponible."""
    
    def filter(self, record: logging.LogRecord) -> bool:
        # Ya procesado por handlers de excepthook
        return True


def get_logs_dir() -> Path:
    """Obtener el directorio de logs del motor.
    
    Usa get_config().logs_dir si está disponible, si no usa fallback documentado.
    """
    try:
        # Intentar obtener del config del motor
        import sys
        VENDOR_PATH = Path(__file__).parent.parent.parent.parent / "vendor" / "document_engine" / "src"
        if str(VENDOR_PATH) not in sys.path:
            sys.path.insert(0, str(VENDOR_PATH))
        
        from documental.config import get_config
        config = get_config()
        logs_dir = config.logs_dir
        if logs_dir is not None:
            return Path(logs_dir)
    except Exception:
        pass
    
    # Fallback documentado: %APPDATA%/TechCyanDesktop/logs
    appdata = os.getenv('APPDATA')
    if appdata:
        return Path(appdata) / "TechCyanDesktop" / "logs"
    
    # Fallback final: home/AppData/Roaming/TechCyanDesktop/logs
    return Path.home() / "AppData" / "Roaming" / "TechCyanDesktop" / "logs"


def setup_logging(log_dir: Optional[Path] = None, level: Optional[int] = None) -> logging.Logger:
    """Configurar logging centralizado para Tech Cyan Desktop Advanced.
    
    Args:
        log_dir: Directorio para archivos de log. Si None, usa get_logs_dir().
        level: Nivel de logging. Si None, usa INFO o DEBUG según TECH_CYAN_LOG_LEVEL.
    
    Returns:
        Logger raíz configurado.
    
    Idempotente: llamar múltiples veces no duplica handlers.
    """
    # Determinar nivel de logging
    if level is None:
        env_level = os.getenv("TECH_CYAN_LOG_LEVEL", "").upper()
        level = getattr(logging, env_level, logging.INFO)
    
    # Obtener directorio de logs
    if log_dir is None:
        log_dir = get_logs_dir()
    
    # Asegurar directorio
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # Logger raíz
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Verificar idempotencia: no duplicar handlers si ya están configurados
    # Buscar si ya existe un RotatingFileHandler con el mismo directorio
    for handler in root_logger.handlers:
        if isinstance(handler, logging.handlers.RotatingFileHandler):
            try:
                handler_path = Path(handler.baseFilename).parent.resolve()
                if handler_path == log_dir.resolve():
                    # Ya configurado para este directorio
                    return root_logger
            except Exception:
                pass
    
    # Crear directorio de logs
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "tech_cyan.log"
    
    # Handler rotativo: 2 MB x 5 archivos
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=2 * 1024 * 1024,  # 2 MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setLevel(level)
    
    # Formato con operation_id
    formatter = SecretRedactingFormatter(
        fmt="%(asctime)s | %(levelname)-8s | %(operation_id)-12s | %(name)s | %(threadName)-12s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(OperationIdFilter())
    
    # Handler de consola (solo para desarrollo)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_formatter = SecretRedactingFormatter(
        fmt="%(asctime)s | %(levelname)-8s | %(operation_id)-12s | %(name)s | %(message)s",
        datefmt="%H:%M:%S"
    )
    console_handler.setFormatter(console_formatter)
    console_handler.addFilter(OperationIdFilter())
    
    # Añadir handlers al logger raíz
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
    
    # Configurar exception hooks
    _install_exception_hooks()
    
    # Log de inicio
    logger = logging.getLogger(__name__)
    logger.info("Logging configurado: %s (nivel=%s)", log_file, logging.getLevelName(level))
    
    return root_logger


# Variable para trackear si los hooks ya están instalados
_exception_hooks_installed = False


def _install_exception_hooks() -> None:
    """Instalar hooks para excepciones no capturadas.
    
    Idempotente: llamar múltiples veces no duplica hooks.
    """
    global _exception_hooks_installed
    
    if _exception_hooks_installed:
        return
    
    # sys.excepthook - excepciones en hilo principal
    original_excepthook = sys.excepthook
    
    def logging_excepthook(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            # Permitir KeyboardInterrupt normal
            original_excepthook(exc_type, exc_value, exc_traceback)
            return
        
        logger = logging.getLogger(__name__)
        logger.critical(
            "Excepción no capturada",
            exc_info=(exc_type, exc_value, exc_traceback)
        )
        original_excepthook(exc_type, exc_value, exc_traceback)
    
    sys.excepthook = logging_excepthook
    
    # threading.excepthook - excepciones en hilos (Python 3.8+)
    if hasattr(threading, 'excepthook'):
        original_threading_excepthook = threading.excepthook
        
        def logging_threading_excepthook(args: threading.ExceptHookArgs):
            logger = logging.getLogger(__name__)
            logger.critical(
                "Excepción no capturada en hilo",
                exc_info=(args.exc_type, args.exc_value, args.exc_traceback)
            )
            original_threading_excepthook(args)
        
        threading.excepthook = logging_threading_excepthook
    
    # Tkinter report_callback_exception - excepciones en callbacks de Tk
    try:
        import tkinter as tk
        
        # Guardar el original si existe
        original_report_callback = getattr(tk, 'report_callback_exception', None)
        
        def logging_report_callback(exc_type, exc_value, exc_traceback):
            logger = logging.getLogger(__name__)
            logger.critical(
                "Excepción no capturada en callback Tk",
                exc_info=(exc_type, exc_value, exc_traceback)
            )
            if original_report_callback:
                original_report_callback(exc_type, exc_value, exc_traceback)
        
        tk.report_callback_exception = logging_report_callback
        
    except ImportError:
        pass
    
    _exception_hooks_installed = True


# Función de conveniencia para tests
def get_test_logger(name: str = "test", log_dir: Optional[Path] = None) -> logging.Logger:
    """Crear un logger configurado para tests con tmp_path."""
    if log_dir is None:
        import tempfile
        log_dir = Path(tempfile.mkdtemp())
    
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    
    # Limpiar handlers existentes
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"{name}.log"
    
    file_handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=2*1024*1024, backupCount=3, encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(SecretRedactingFormatter(
        fmt="%(asctime)s | %(levelname)-8s | %(operation_id)-12s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))
    file_handler.addFilter(OperationIdFilter())
    
    logger.addHandler(file_handler)
    logger.propagate = False
    
    return logger


# Auto-configurar si se ejecuta como script principal
if __name__ == "__main__":
    # Demo rápido
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        setup_logging(Path(tmpdir), logging.DEBUG)
        
        logger = logging.getLogger(__name__)
        
        # Test operation_id
        set_operation_id("test-op-123")
        logger.info("Mensaje con operation_id")
        reset_operation_id(set_operation_id("test-op-123"))
        
        # Test secret redaction
        logger.info("API key: sk-12345678901234567890")
        logger.info("Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9")
        logger.info("URL: https://api.example.com?api_key=secret123")
        
        # Test exception
        try:
            raise ValueError("Test error with api_key=secret123")
        except ValueError:
            logging.getLogger(__name__).exception("Error con secreto")
        
        print(f"\nLogs escritos en: {Path(__file__).parent / 'logs' / 'tech_cyan.log'}")