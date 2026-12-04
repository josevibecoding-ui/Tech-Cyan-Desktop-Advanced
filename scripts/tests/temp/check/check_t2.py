with open('scripts/tests/test_ra01_ra02_deterministic.py', 'rb') as f:
    content = f.read()

idx = content.find(b'def test_ra01_exception_during_transaction_sqlite_rollback():')
if idx >= 0:
    next_func = content.find(b'def test_', idx + 50)
    if next_func >= 0:
        t2_content = content[idx:next_func]
        lines = t2_content.split(b'\r\n')
        for i, line in enumerate(lines):
            if b'try:' in line or b'except' in line or b'finally:' in line or b'def test_' in line or b'finally' in line or b'pass' in line:
                print(f'{i}: {line.decode("utf-8", errors="replace")}')
