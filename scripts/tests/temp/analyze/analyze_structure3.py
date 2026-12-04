with open('scripts/tests/test_ra01_ra02_deterministic.py', 'rb') as f:
    content = f.read()

idx = content.find(b'def test_ra01_exception_during_transaction_sqlite_rollback():')
if idx >= 0:
    test_content = content[idx:idx+5000]
    lines = test_content.split(b'\r\n')
    with open('structure_output2.txt', 'w', encoding='utf-8') as out:
        for i, line in enumerate(lines):
            if b'try:' in line or b'except' in line or b'finally:' in line or b'def test_' in line or b'finally' in line or b'pass' in line or b'def test_ra01_recover' in line or b'    finally' in line or b'        finally' in line:
                out.write(f'{i}: {line.decode("utf-8", errors="replace")}\n')
            elif i < 120:
                out.write(f'{i}: {line.decode("utf-8", errors="replace")}\n')
