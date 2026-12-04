# Verificar que los 5 tests CON únicos no existen en gui_integration
with open('scripts/tests/test_f4_1_gui_integration.py', 'r', encoding='utf-8') as f:
    content = f.read()

for name in ['test_con_01_limpieza_bloquea_limpieza', 'test_con_02_limpieza_bloquea_validacion', 'test_con_03_limpieza_bloquea_reindex', 'test_con_04_validacion_bloquea_limpieza', 'test_con_05_reindex_bloquea_limpieza']:
    if name in content:
        print(f'EXISTE en gui_integration: {name}')
    else:
        print(f'NO existe en gui_integration: {name}')