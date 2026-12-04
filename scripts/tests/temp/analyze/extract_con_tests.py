# Extraer los 5 tests CON únicos de integration_logic.py
with open('scripts/tests/test_f4_1_integration_logic.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the CON test functions
import re

# Search for the 5 unique CON tests
tests_to_find = [
    'test_con_01_limpieza_bloquea_limpieza',
    'test_con_02_limpieza_bloquea_validacion', 
    'test_con_03_limpieza_bloquea_reindex',
    'test_con_04_validacion_bloquea_limpieza',
    'test_con_05_reindex_bloquea_limpieza'
]

for test_name in tests_to_find:
    # Find the function definition and its body
    pattern = rf'(def {test_name}\(\):.*?)(?=\ndef |\n# ====|\nif __name__)'
    match = re.search(pattern, content, re.DOTALL)
    if match:
        print(f"\n{'='*80}")
        print(f"### {test_name}")
        print(f"{'='*80}")
        print(match.group(1)[:3000])
    else:
        print(f"NOT FOUND: {test_name}")