# Verificar casos DTO en integration_logic
with open('scripts/tests/test_f4_1_integration_logic.py', 'r', encoding='utf-8') as f:
    content = f.read()

import re
match = re.search(r'(def test_dto_presentacion_casos\(\):.*?)(?=\ndef |\n# ====)', content, re.DOTALL)
if match:
    print(match.group(1)[:5000])