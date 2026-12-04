with open('scripts/tests/test_ra01_ra02_deterministic.py', 'rb') as f:
    content = f.read()

idx = content.find(b'def test_ra01_exception_during_transaction_sqlite_rollback():')
if idx >= 0:
    test_content = content[idx:idx+5000]
    lines = test_content.split(b'\r\n')
    with open('structure_output10.txt', 'wb') as out:
        for i, line in enumerate(lines):
            if i >= 88:
                out.write(f'{i}: '.encode('utf-8') + line + b'\r\n')
