# Verificar casos DTO en gui_integration
with open('scripts/tests/test_f4_1_gui_integration.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find test_dto_presentacion_casos
import re
match = re.search(r'(def test_dto_presentacion_casos\(\):.*?)(?=\ndef |\n# ====)', content, re.DOTALL)
if match:
    print(match.group(1)[:5000])