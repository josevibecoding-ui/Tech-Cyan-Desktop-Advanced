with open('scripts/tests/test_ra01_ra02_deterministic.py', 'rb') as f:
    content = f.read()

idx = content.find(b'def test_ra01_exception_during_transaction_sqlite_rollback():')
if idx >= 0:
    test_content = content[idx:idx+5000]
    lines = test_content.split(b'\r\n')
    with open('structure_output7.txt', 'w', encoding='utf-8') as out:
        for i, line in enumerate(lines):
            if i >= 88 and i < 130:
                out.write(f'{i}: {line.decode("utf-8", errors="replace")}\n')
