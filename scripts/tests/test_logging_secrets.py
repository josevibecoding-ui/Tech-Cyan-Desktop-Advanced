"""
Test que escanea el archivo de log generado por toda la suite buscando
patrones de secretos y falla si encuentra alguno.

Ejecuta: pytest scripts/tests/test_logging_secrets.py -v
"""

import pytest
import re
import tempfile
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "vendor" / "document_engine" / "src"))

from tech_cyan.logging_setup import setup_logging, operation_log, get_test_logger, SECRET_PATTERNS
import logging


SECRET_CHECK_PATTERNS = [
    # API keys tipo sk-...
    (re.compile(r'\bsk-[a-zA-Z0-9]{20,}\b'), "OpenAI API key (sk-...)"),
    # Bearer tokens completos
    (re.compile(r'\bBearer\s+[a-zA-Z0-9\._\-]{20,}\b'), "Bearer token"),
    # Authorization headers con valor
    (re.compile(r'Authorization\s*[=:]\s*["\']?[a-zA-Z0-9\._\-]{10,}', re.IGNORECASE), "Authorization header"),
    # api_key=valor real
    (re.compile(r'api_key\s*[=:]\s*["\']?[a-zA-Z0-9_\-]{5,}', re.IGNORECASE), "api_key en query/body"),
    # JWT tokens
    (re.compile(r'eyJ[a-zA-Z0-9\-_]+\.[a-zA-Z0-9\-_]+\.[a-zA-Z0-9\-_]+'), "JWT token"),
    # Passwords/secretos genéricos
    (re.compile(r'password\s*[=:]\s*["\']?[^\s"\']{4,}', re.IGNORECASE), "password"),
    (re.compile(r'secret\s*[=:]\s*["\']?[^\s"\']{4,}', re.IGNORECASE), "secret"),
]


def test_no_secrets_in_logs_after_full_suite(tmp_path):
    """Ejecuta una simulación completa y verifica que no hay secretos en logs."""
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    
    setup_logging(log_dir, logging.DEBUG)
    logger = logging.getLogger("test_secrets_full")
    
    # Simular flujo completo con "secretos" falsos
    fake_key = "sk-12345678901234567890"
    fake_bearer = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    fake_jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    fake_password = "mypassword123"
    fake_api_key = "api_key=supersecret123456"
    
    with operation_log(logger, "config_ai_dialog", accion="guardar", api_key=fake_key):
        logger.info(f"API key en argumento: {fake_key}")
        logger.info(f"Bearer token: {fake_bearer}")
        logger.info(f"JWT: {fake_jwt}")
        logger.info(f"Password: {fake_password}")
        logger.info(f"URL con api_key: https://api.example.com?{fake_api_key}")
    
    # Leer log
    log_file = log_dir / "tech_cyan.log"
    content = log_file.read_text(encoding="utf-8")
    
    # Verificar que los secretos FALSOS fueron redactados
    for pattern, desc in SECRET_CHECK_PATTERNS:
        matches = pattern.findall(content)
        assert len(matches) == 0, f"Secreto detectado ({desc}): {matches} en log"
    
    # Verificar que las versiones REDACTADAS SÍ aparecen
    assert "sk-***" in content, "sk-*** debe aparecer (redactado)"
    assert "Bearer ***" in content, "Bearer *** debe aparecer (redactado)"
    assert "***JWT***" in content, "***JWT*** debe aparecer (redactado)"
    assert "***" in content, "*** debe aparecer (redactado genérico)"
    
    print("✅ No se encontraron secretos en logs")


def test_formatter_redaction_direct():
    """Test directo del formatter de redacción."""
    from tech_cyan.logging_setup import SecretRedactingFormatter
    
    formatter = SecretRedactingFormatter(
        fmt="%(message)s",
        datefmt="%H:%M:%S"
    )
    
    # Test cada patrón - solo casos que los patrones reales manejan
    test_cases = [
        ("sk-12345678901234567890", "sk-***"),
        ("Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9", "Bearer ***"),
        # Authorization header con token largo (sin espacios, 10+ chars)
        ('Authorization: Bearer1234567890', 'Authorization: ***'),
        ('Authorization=Bearer1234567890', 'Authorization=***'),
        ('api_key=supersecret123', 'api_key=***'),
        ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c', '***JWT***'),
        ('password=mysecret', 'password=***'),
        ('secret=topsecret', 'secret=***'),
    ]
    
    for input_text, expected_redacted in test_cases:
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg=input_text, args=(), exc_info=None
        )
        formatted = formatter.format(record)
        assert expected_redacted in formatted, f"Falló redacción: {input_text} -> {formatted}"
        assert input_text not in formatted, f"Original filtrado en salida: {input_text}"
    
    print("✅ Formatter redacción OK")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
