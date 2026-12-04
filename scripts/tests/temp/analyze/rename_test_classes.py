with open('scripts/tests/test_integration_adapter_bd.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Rename test classes
content = content.replace('class TestE2E_FlujoA_Inicializacion:', 'class TestIntegracionAdapterBD_FlujoA_Inicializacion:')
content = content.replace('class TestE2E_FlujoB_Coleccion:', 'class TestIntegracionAdapterBD_FlujoB_Coleccion:')
content = content.replace('class TestE2E_FlujoC_DocumentosYBusqueda:', 'class TestIntegracionAdapterBD_FlujoC_DocumentosYBusqueda:')
content = content.replace('class TestE2E_FlujoD_Mantenimiento:', 'class TestIntegracionAdapterBD_FlujoD_Mantenimiento:')
content = content.replace('class TestE2E_FlujoE_Configuracion:', 'class TestIntegracionAdapterBD_FlujoE_Configuracion:')
content = content.replace('class TestE2E_FlujoF_Cierre:', 'class TestIntegracionAdapterBD_FlujoF_Cierre:')
content = content.replace('class TestE2E_Aislamiento:', 'class TestIntegracionAdapterBD_Aislamiento:')

# Update docstrings
content = content.replace('"""A. Inicialización: crear config temporal, inicializar Adapter, obtener estado."""', '"""A. Inicialización: crear config temporal, inicializar Adapter, obtener estado."""')
content = content.replace('"""B. Colección: configurar ruta, consultar estado, escanear directorio sintético."""', '"""B. Colección: configurar ruta, consultar estado, escanear directorio sintético."""')
content = content.replace('"""C. Documentos y Búsqueda: insertar, buscar, consultar, preguntar."""', '"""C. Documentos y Búsqueda: insertar, buscar, consultar, preguntar."""')
content = content.replace('"""D. Mantenimiento: validar, reindexar, limpiar."""', '"""D. Mantenimiento: validar, reindexar, limpiar."""')
content = content.replace('"""E. Configuración: proveedor, modelo, base_url, colección."""', '"""E. Configuración: proveedor, modelo, base_url, colección."""')
content = content.replace('"""F. Cierre: adapter.close() libera recursos."""', '"""F. Cierre: adapter.close() libera recursos."""')
content = content.replace('"""Aislamiento: sin colección real, sin credenciales reales, sin red."""', '"""Aislamiento: sin colección real, sin credenciales reales, sin red."""')

with open('scripts/tests/test_integration_adapter_bd.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Done")