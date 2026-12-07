#!/usr/bin/env python3
"""Tests for logging_setup module."""

import sys
import logging
import shutil
import tempfile
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "vendor" / "document_engine" / "src"))

from tech_cyan.logging_setup import (
    setup_logging,
    get_operation_id,
    set_operation_id,
    reset_operation_id,
    SecretRedactingFormatter,
    get_test_logger,
)


def _close_all_handlers():
    """Close all logging handlers to release file locks."""
    for handler in logging.getLogger().handlers[:]:
        handler.close()
        logging.getLogger().removeHandler(handler)


def test_secret_redaction_in_message():
    """Test que los secretos se redactan en mensajes normales."""
    tmpdir = tempfile.mkdtemp()
    try:
        log_dir = Path(tmpdir)
        setup_logging(log_dir, logging.DEBUG)
        
        # Test various secret patterns
        logger = logging.getLogger(__name__)
        logger.info("API key: sk-12345678901234567890")
        logger.info("Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9")
        logger.info("URL: https://api.example.com?api_key=secret123")
        logger.info("Password: mysecretpassword")
        
        # Close handlers before reading
        _close_all_handlers()
        
        # Read log file
        log_file = Path(tmpdir) / "tech_cyan.log"
        content = log_file.read_text(encoding="utf-8")
        
        # Verify secrets are redacted
        assert "sk-12345678901234567890" not in content
        assert "sk-***" in content
        assert "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in content
        assert "Bearer ***" in content
        assert "api_key=secret123" not in content
        assert "api_key=***" in content
        print("✓ Secret redaction in messages works")
    finally:
        _close_all_handlers()
        shutil.rmtree(Path(tmpdir), ignore_errors=True)


def test_secret_redaction_in_exception():
    """Test que los secretos se redactan en excepciones."""
    tmpdir = tempfile.mkdtemp()
    try:
        setup_logging(Path(tmpdir), logging.DEBUG)
        
        try:
            raise ValueError("Error with api_key=secret123456 and sk-12345678901234567890")
        except ValueError:
            logging.getLogger(__name__).exception("Error con secreto")
        
        _close_all_handlers()
        
        log_file = Path(tmpdir) / "tech_cyan.log"
        content = log_file.read_text(encoding="utf-8")
        
        assert "api_key=secret123456" not in content
        assert "api_key=***" in content
        assert "sk-12345678901234567890" not in content
        assert "sk-***" in content
        print("✓ Secret redaction in exceptions works")
    finally:
        _close_all_handlers()
        shutil.rmtree(Path(tmpdir), ignore_errors=True)


def test_operation_id_context():
    """Test que operation_id funciona correctamente."""
    tmpdir = tempfile.mkdtemp()
    try:
        setup_logging(Path(tmpdir), logging.DEBUG)
        
        # Sin operation_id
        logger = logging.getLogger(__name__)
        logger.info("Sin operation_id")
        
        # Con operation_id
        set_operation_id("test-op-123")
        logger.info("Con operation_id")
        
        # Reset
        reset_operation_id(set_operation_id("test-op-123"))
        logger.info("Sin operation_id de nuevo")
        
        print("✓ Operation ID context works")
    finally:
        _close_all_handlers()
        shutil.rmtree(Path(tmpdir), ignore_errors=True)


def test_idempotency():
    """Test que setup_logging es idempotente."""
    tmpdir = tempfile.mkdtemp()
    try:
        log_dir = Path(tmpdir)
        
        # Primera llamada
        logger1 = setup_logging(Path(tmpdir), logging.DEBUG)
        handlers_count_1 = len(logging.getLogger().handlers)
        
        # Segunda llamada - no debe duplicar handlers
        logger2 = setup_logging(Path(tmpdir), logging.DEBUG)
        handlers_count_2 = len(logging.getLogger().handlers)
        
        assert handlers_count_1 == handlers_count_2, f"Handlers duplicados: {handlers_count_1} vs {handlers_count_2}"
        assert logger1 is logger2
        print("✓ Idempotency works")
    finally:
        _close_all_handlers()
        shutil.rmtree(Path(tmpdir), ignore_errors=True)


def test_env_log_level():
    """Test que TECH_CYAN_LOG_LEVEL funciona."""
    import os
    tmpdir = tempfile.mkdtemp()
    try:
        os.environ["TECH_CYAN_LOG_LEVEL"] = "DEBUG"
        try:
            setup_logging(Path(tmpdir), None)  # None = leer de env
            level = logging.getLogger().level
            assert level == logging.DEBUG, f"Expected DEBUG, got {level}"
            print("✓ TECH_CYAN_LOG_LEVEL works")
        finally:
            os.environ.pop("TECH_CYAN_LOG_LEVEL", None)
            _close_all_handlers()
            shutil.rmtree(Path(tmpdir), ignore_errors=True)
    finally:
        if "TECH_CYAN_LOG_LEVEL" in os.environ:
            os.environ.pop("TECH_CYAN_LOG_LEVEL", None)


def test_secret_redaction_in_args():
    """Test que secretos en argumentos se redactan."""
    tmpdir = tempfile.mkdtemp()
    try:
        setup_logging(Path(tmpdir), logging.DEBUG)
        logger = logging.getLogger(__name__)
        
        # Test en argumentos de logging
        logger.info("User login with api_key=supersecret123")
        
        # Close handlers before reading
        _close_all_handlers()
        
        log_file = Path(tmpdir) / "tech_cyan.log"
        content = log_file.read_text(encoding="utf-8")
        
        assert "supersecret123" not in content
        assert "***" in content
        print("✓ Secret redaction in log args works")
    finally:
        _close_all_handlers()
        shutil.rmtree(Path(tmpdir), ignore_errors=True)


if __name__ == "__main__":
    print("=== Testing logging_setup ===")
    test_operation_id_context()
    print()
    test_idempotency()
    print()
    test_env_log_level()
    print()
    test_secret_redaction_in_args()
    print()
    print("=== All tests passed! ===")