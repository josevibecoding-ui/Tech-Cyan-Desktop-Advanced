"""
Test que verifica la infraestructura de logging: operation_log context manager,
operation_id contextvars, y secret redaction.

Ejecuta: pytest scripts/tests/test_logging_matrix.py -v
"""

import pytest
import sys
import logging
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "vendor" / "document_engine" / "src"))

from tech_cyan.logging_setup import setup_logging, operation_log, get_operation_id, get_test_logger


def test_operation_log_context_manager(tmp_path):
    """Verifica que operation_log genera operation_id y lo usa en logs INICIO/FIN."""
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    setup_logging(log_dir, logging.DEBUG)
    
    logger = logging.getLogger("test_op_log")
    
    with operation_log(logger, "test_op", clave="valor") as op_id:
        assert get_operation_id() == op_id
        logger.info("dentro_del_contexto")
    
    log_file = log_dir / "tech_cyan.log"
    content = log_file.read_text(encoding="utf-8")
    assert op_id in content
    assert "INICIO TEST_OP" in content
    assert "FIN TEST_OP" in content
    assert "dentro_del_contexto" in content


def test_operation_id_isolation(tmp_path):
    """Verifica que operation_id es independiente por contexto."""
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    setup_logging(log_dir, logging.DEBUG)
    
    logger = logging.getLogger("test_isolation")
    
    with operation_log(logger, "op1") as id1:
        id_in_ctx1 = get_operation_id()
        assert id_in_ctx1 == id1
    
    with operation_log(logger, "op2") as id2:
        id_in_ctx2 = get_operation_id()
        assert id_in_ctx2 == id2
        assert id_in_ctx2 != id_in_ctx1


def test_operation_log_exception_handling(tmp_path):
    """Verifica que operation_log loggea excepción y la re-lanza."""
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    setup_logging(log_dir, logging.DEBUG)
    
    logger = logging.getLogger("test_exception")
    
    try:
        with operation_log(logger, "failing_op"):
            raise ValueError("test error")
    except ValueError:
        pass
    
    log_file = log_dir / "tech_cyan.log"
    content = log_file.read_text(encoding="utf-8")
    assert "ERROR FAILING_OP" in content
    assert "ValueError" in content


def test_generate_operation_id():
    """Verifica que generate_operation_id genera IDs únicos con prefijo."""
    from tech_cyan.logging_setup import generate_operation_id
    
    id1 = generate_operation_id("test")
    id2 = generate_operation_id("test")
    assert id1.startswith("test-")
    assert id2.startswith("test-")
    assert id1 != id2


def test_operation_log_nested_contexts(tmp_path):
    """Verifica que operation_log funciona con contextos anidados."""
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    setup_logging(log_dir, logging.DEBUG)
    
    logger = logging.getLogger("test_nested")
    
    with operation_log(logger, "outer") as outer_id:
        logger.info("outer_start")
        with operation_log(logger, "inner") as inner_id:
            logger.info("inner_log")
            assert get_operation_id() == inner_id
        assert get_operation_id() == outer_id
        logger.info("outer_end")
    
    log_file = log_dir / "tech_cyan.log"
    content = log_file.read_text(encoding="utf-8")
    assert content.count(outer_id) >= 2
    assert content.count(inner_id) >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
